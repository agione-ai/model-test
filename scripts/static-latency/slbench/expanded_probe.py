"""跑增量用例并保存可用于脱敏对账的请求关联。"""
import json
import re
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.request import Request
from uuid import uuid4

from .expanded_cases import Case, content_cases, parameter_cases, tool_continuation, tool_request
from .closure_wire import analyze_wire
from .expanded_tool_stream import tool_stream_payload
from .feature_fixture_probe import body_for
from .gateway import OPENER
from .header_fixture_probe import response_snapshot
from .tool_fixture_probe import text_result
from .tool_fixture_provision import SPECS
from .tool_sse_contract import events


def marker(scenario, nonce):
    return f'feature-fixture:{scenario}:{nonce}'


def decode_stream(slug, raw):
    frames = list(events(raw))
    active = frames[:-1] if frames and frames[-1].get('type') == '[DONE]' and slug != 'chat' else frames
    if not active or any(f.get('type') == '[invalid-json]' for f in active):
        return None, False, False
    if slug == 'chat':
        text = ''.join(c.get('delta', {}).get('content') or '' for f in active for c in f.get('choices', []))
        return text, active[-1].get('type') == '[DONE]', any(isinstance(f.get('usage'), dict) for f in active)
    end, event, value = ('response.completed', 'response.output_text.delta', lambda f: f.get('delta', '')) if slug == 'responses' else (
        'message_stop', 'content_block_delta', lambda f: f.get('delta', {}).get('text', ''))
    return ''.join(value(f) for f in active if f.get('type') == event), active[-1].get('type') == end, False


def call(client, slug, version, case, nonce, entry, origin, key):
    spec = SPECS[slug]
    if entry == 'direct':
        url = f'{origin.rstrip("/")}/mocker/{spec.code}{spec.agione_endpoint_path}'
        auth = {'x-api-key': key} if slug == 'messages' else {'Authorization': 'Bearer ' + key}
    else:
        url = client.inference_url(spec.agione_endpoint_path)
        auth = client.inference_headers(spec.protocol)
    headers = {**auth, 'Content-Type': 'application/json', 'Accept-Language': 'en-US',
               'Accept': 'text/event-stream' if case.body.get('stream') else 'application/json'}
    if version:
        headers['anthropic-version'] = version
    req = Request(url, data=json.dumps(case.body).encode(), headers=headers, method='POST')
    row = {'case': case.name, 'scenario': case.scenario, 'nonce': nonce, 'entry': entry, 'protocol': slug,
           'version': version, 'expected': case.expected, 'expectedErrorPath': case.error,
           'expectedContentType': 'text/event-stream' if case.body.get('stream') and not case.error else 'application/json'}
    if case.error:
        row['expectedHttp'] = case.error_http
        row['expectPublicPath'] = case.public_path
    try:
        try:
            response = OPENER.open(req, timeout=15)
        except HTTPError as exc:
            response = exc
        with response:
            h = response_snapshot(response, (key, client.model_key))
            row.update(http=response.code, requestId=h.get('requestid') or h.get('request-id') or h.get('x-request-id'),
                       contentType=h.get('content-type'))
            data = response.read(262145)
        if len(data) > 262144:
            return {**row, 'transportError': 'response_size_limit'}, {}
        if row.get('contentType') == 'text/event-stream':
            # 仅记录安全且固定的结束哨兵，便于对照原生终态后是否有额外包装。
            row['doneSentinel'] = any(line.strip() == b'data: [DONE]' for line in data.splitlines())
    except (URLError, OSError, HTTPException) as exc:
        return {**row, 'transportError': type(exc).__name__}, {}
    payload = {}
    try:
        if case.error:
            err = json.loads(data).get('error') or {}
            param = err.get('param')
            code = err.get('code')
            message = err.get('message')
            row['errorParam'] = param if param == case.error else None
            row['errorCode'] = code if code in ('model_unavailable', 'provider_invalid_request', 'invalid_value',
                                                'unsupported_parameter') else None
            # 不持久化任意供应商文本，Messages 使用安全字段名作为是否公开路径的判定。
            named = isinstance(message, str) and re.search(r'(?<!\w)' + re.escape(case.error) + r'(?!\w)', message)
            row['publicPathMatched'] = param == case.error or bool(named)
            row['clientCheck'] = (row['http'] == case.error_http and row['contentType'] == 'application/json'
                                  and row['publicPathMatched'] == case.public_path)
        elif case.scenario == 'expand-reason-wire' or case.scenario.startswith('expand-terminal-'):
            stream = case.body.get('stream', False)
            expected_media = 'text/event-stream' if stream else 'application/json'
            checked, replay = analyze_wire(slug, case.scenario, nonce, data, stream)
            row['clientCheck'] = row['http'] == 200 and row['contentType'] == expected_media and checked
            if stream and not checked:
                # 仅给失败流保留受控终态名称；不把事件正文带入证据。
                kinds = {'error', 'platform_error', 'response.completed', 'response.incomplete', 'response.failed', 'message_stop', '[DONE]'}
                terminal = [x for x in events(data) if x.get('type') in kinds][-4:]
                row['wireTerminals'] = [x.get('type') for x in terminal]
                row['wireErrorCodes'] = [x['code'] for x in terminal if x.get('code') in
                                         ('output_token_limit_reached', 'model_unavailable', 'provider_usage_invalid')]
            return row, replay
        elif case.body.get('stream'):
            if case.scenario == 'expand-multi':
                calls = extract_calls(slug, tool_stream_payload(slug, data), nonce)
                row['clientCheck'] = row['http'] == 200 and row['contentType'] == 'text/event-stream' and len(calls) == 2
                return row, calls
            text, done, usage = decode_stream(slug, data)
            row['clientCheck'] = (row['http'] == 200 and row['contentType'] == 'text/event-stream' and done
                                  and (json.loads(text) == {'result': {'scores': [1, 2]}} if case.scenario == 'expand-schema'
                                       else text == 'expanded-ok:' + nonce) and (not case.usage or usage))
            if case.usage:
                row['usageObserved'] = usage
        else:
            payload = json.loads(data)
            if case.scenario == 'expand-multi':
                calls = extract_calls(slug, payload, nonce)
                row['clientCheck'] = row['http'] == 200 and len(calls) == 2
                return row, calls
            text = text_result(slug, payload)
            row['clientCheck'] = row['http'] == 200 and (
                json.loads(text) == {'nonce': nonce, 'ok': True} if case.scenario == 'expand-basic-schema' else text == 'expanded-ok:' + nonce)
    except (ValueError, KeyError, AttributeError, TypeError, IndexError):
        row['clientCheck'] = False
    return row, payload


def extract_calls(slug, payload, nonce):
    if slug == 'chat':
        choice = payload['choices'][0]
        if choice['finish_reason'] != 'tool_calls':
            return []
        raw = choice['message']['tool_calls']
    elif slug == 'responses':
        raw = [o for o in payload['output'] if o.get('type') == 'function_call']
    else:
        if payload['stop_reason'] != 'tool_use':
            return []
        raw = [o for o in payload['content'] if o.get('type') == 'tool_use']
    if len(raw) != 2:
        return []
    calls = []
    for item, key in zip(raw, ('alpha', 'beta')):
        fid, name, args = 'call_' + nonce + '_' + key, 'scene3_' + key, {'key': key}
        if slug == 'chat' and (item['id'], item['function']['name'], json.loads(item['function']['arguments'])) == (fid, name, args):
            calls.append({'id': fid, 'type': 'function', 'function': {'name': name, 'arguments': json.dumps(args)}})
        elif slug == 'responses' and (item['call_id'], item['name'], json.loads(item['arguments'])) == (fid, name, args):
            calls.append({'type': 'function_call', 'call_id': fid, 'name': name, 'arguments': json.dumps(args)})
        elif slug == 'messages' and (item['id'], item['name'], item['input']) == (fid, name, args):
            calls.append({'type': 'tool_use', 'id': fid, 'name': name, 'input': args})
    return calls if len(calls) == 2 else []


def probe(client, origin, key, targets):
    for slug, spec in SPECS.items():
        for version in (('2023-06-01', '2026-10-21') if slug == 'messages' else (None,)):
            for entry in ('direct', 'gateway'):
                model = spec.model if entry == 'direct' else targets[slug]['model']
                for name, fields, expected, error in parameter_cases(slug, version):
                    nonce = uuid4().hex
                    if name == 'default':
                        expected = {'top_p': '[absent]'}
                    body = {**body_for(slug, model, marker('expand-params', nonce)), **fields}
                    case = Case(name, 'expand-params', body, expected, error, name == 'stream_options_usage')
                    yield call(client, slug, version, case, nonce, entry, origin, key)[0]
                nonce = uuid4().hex
                for case in content_cases(slug, model, lambda scenario: marker(scenario, nonce)):
                    yield call(client, slug, version, case, nonce, entry, origin, key)[0]
                    nonce = uuid4().hex
                if slug == 'responses':
                    purpose = 'expand-conflict'
                    body = {**body_for(slug, model, marker(purpose, nonce)), 'conversation': {'id': 'conv_fixture_' + nonce},
                            'previous_response_id': 'resp_mock-' + nonce}
                    yield call(client, slug, version, Case('mutually_exclusive_state', purpose, body, {'matched': True}, 'previous_response_id'),
                               nonce, entry, origin, key)[0]
                yield from probe_tools(client, slug, version, entry, origin, key, model)


def probe_tools(client, slug, version, entry, origin, key, model, *, matrix=None, compare_chat_null=False):
    matrix = matrix if matrix is not None else {mode: ('reversed', 'duplicate', 'partial') for mode in ('json', 'sse')}
    for mode, orders in matrix.items():
        for order in orders:
            nonce = uuid4().hex
            first = tool_request(slug, model, marker('expand-multi', nonce))
            first['stream'] = mode == 'sse'
            label = mode + '_' + order
            start = Case('two_tools_for_' + label, 'expand-multi', first, {'matched': True})
            initial, calls = call(client, slug, version, start, nonce, entry, origin, key)
            yield initial
            if not initial.get('clientCheck'):
                yield {'case': label, 'scenario': 'expand-multi-result', 'protocol': slug, 'version': version,
                       'entry': entry, 'nonce': nonce, 'blocked': 'first_round_missing_two_valid_calls'}
                continue
            body = tool_continuation(slug, model, marker('expand-multi-result', nonce), first, calls, order,
                                     chat_content=None if compare_chat_null else '')
            body['stream'] = mode == 'sse'
            error = None if order == 'reversed' else 'input' if slug == 'responses' else 'messages'
            expected = {'matched': not error, 'resultCount': 1 if order == 'partial' else 2}
            if compare_chat_null and slug == 'chat':
                expected['assistantContentShape'] = 'null'
            followup = Case(label, 'expand-multi-result', body, expected, error)
            yield call(client, slug, version, followup, nonce, entry, origin, key)[0]
