"""为三个协议发起确定性工具回填，检查正例、错 ID 以及缺失/错误结果。"""
import json
from urllib.error import HTTPError
from urllib.request import Request
from uuid import uuid4

from .gateway import OPENER
from .tool_fixture_provision import SPECS

TOOL = 'contract_lookup'


def build_case(slug, model, nonce):
    prompt = f'tool-fixture:{nonce}'
    schema = {'type': 'object', 'properties': {'nonce': {'type': 'string'}}, 'required': ['nonce'],
              'additionalProperties': False}
    base = {'model': model, 'stream': False}
    first = {'role': 'user', 'content': prompt}
    if slug == 'chat':
        return {**base, 'messages': [first], 'max_completion_tokens': 128, 'parallel_tool_calls': False,
                'tools': [{'type': 'function', 'function': {'name': TOOL, 'parameters': schema, 'strict': True}}],
                'tool_choice': {'type': 'function', 'function': {'name': TOOL}}}
    if slug == 'responses':
        return {**base, 'input': prompt, 'max_output_tokens': 128, 'store': False, 'parallel_tool_calls': False,
                'tools': [{'type': 'function', 'name': TOOL, 'parameters': schema, 'strict': True}],
                'tool_choice': {'type': 'function', 'name': TOOL}}
    return {**base, 'messages': [first], 'max_tokens': 128, 'tools': [{'name': TOOL, 'input_schema': schema}],
            'tool_choice': {'type': 'tool', 'name': TOOL, 'disable_parallel_tool_use': True}}


def extract_call(slug, response):
    if slug == 'chat':
        choice = response['choices'][0]
        finish = choice['finish_reason']
        call, = choice['message']['tool_calls']
        fun = call['function']
        return call['id'], fun['name'], json.loads(fun['arguments']), finish == 'tool_calls'
    if slug == 'responses':
        call, = [x for x in response['output'] if x.get('type') == 'function_call']
        return call['call_id'], call['name'], json.loads(call['arguments']), response.get('status') == 'completed'
    call, = [x for x in response['content'] if x.get('type') == 'tool_use']
    return call['id'], call['name'], call['input'], response.get('stop_reason') == 'tool_use'


def continuation(slug, initial, call_id, nonce, variant):
    # 使用本轮实际返回的调用 ID；负例只改一个变量，不执行任何真实工具。
    result_id = f'call_wrong_{nonce}' if variant == 'wrongId' else call_id
    result = f'fixture-result:{nonce}' if variant != 'wrongResult' else 'fixture-result:' + '0' * 32
    args = {'nonce': nonce}
    encoded = json.dumps(args, separators=(',', ':'))
    base = {k: v for k, v in initial.items() if k not in ('tools', 'tool_choice')}
    if slug == 'chat':
        assistant = {'role': 'assistant', 'content': None, 'tool_calls': [
            {'type': 'function', 'id': call_id, 'function': {'name': TOOL, 'arguments': encoded}}]}
        return {**base, 'messages': [*base['messages'], assistant, {'role': 'tool', 'tool_call_id': result_id, 'content': result}]}
    if slug == 'responses':
        return {**base, 'input': [{'role': 'user', 'content': initial['input']},
                                  {'type': 'function_call', 'call_id': call_id, 'name': TOOL, 'arguments': encoded},
                                  {'type': 'function_call_output', 'call_id': result_id, 'output': result}]}
    assistant = {'role': 'assistant', 'content': [{'type': 'tool_use', 'id': call_id, 'name': TOOL, 'input': args}]}
    followup = {'role': 'user', 'content': [{'type': 'tool_result', 'tool_use_id': result_id, 'content': result}]}
    return {**base, 'messages': [*base['messages'], assistant, followup]}


def text_result(slug, response):
    if slug == 'chat':
        choice = response['choices'][0]
        return choice['message']['content'] if choice['finish_reason'] == 'stop' and not choice['message'].get('tool_calls') else None
    if slug == 'responses' and response.get('status') == 'completed' and not any(i.get('type') == 'function_call' for i in response['output']):
        return ''.join(c['text'] for i in response['output'] for c in i.get('content', []) if c.get('type') == 'output_text')
    if slug == 'messages' and response.get('stop_reason') == 'end_turn' and not any(i.get('type') == 'tool_use' for i in response['content']):
        return ''.join(c['text'] for c in response['content'] if c.get('type') == 'text')
    return None


def invoke(client, slug, body, version):
    spec = SPECS[slug]
    headers = {**client.inference_headers(spec.protocol), 'Accept': 'application/json'}
    if slug == 'messages':
        headers['anthropic-version'] = version
    req = Request(client.inference_url(spec.agione_endpoint_path), headers=headers, method='POST',
                  data=json.dumps(body, separators=(',', ':')).encode())
    try:
        res = OPENER.open(req, timeout=15)
    except HTTPError as exc:
        res = exc
    except OSError as exc:
        return {'http': None, 'transportError': type(exc).__name__}, {}
    with res:
        try:
            parsed = json.loads(res.read(262144))
            if not isinstance(parsed, dict):
                parsed = {}
        except (ValueError, OSError):
            parsed = {}
        error = parsed.get('error')
        error = error if isinstance(error, dict) else {}
        return {'http': res.code, 'requestId': res.headers.get('x-request-id') or res.headers.get('request-id')
                                            or res.headers.get('requestid'),
                'responseId': parsed.get('id'), 'errorCode': error.get('code'), 'errorParam': error.get('param')}, parsed


def probe(client, slug, model, version='2023-06-01'):
    nonce = uuid4().hex
    request = build_case(slug, model, nonce)
    record = {'protocol': slug, 'nonce': nonce, 'anthropicVersion': version if slug == 'messages' else None, 'cases': []}

    def run(label, body):
        response, payload = invoke(client, slug, body, version)
        row = {'case': label, 'sent': body, **response, 'pass': False}
        record['cases'].append(row)
        return row, payload

    row, payload = run('call', request)
    try:
        call_id, name, args, finished = extract_call(slug, payload)
        row['pass'] = row['http'] == 200 and finished and name == TOOL and args == {'nonce': nonce} and call_id == f'call_fixture_{nonce}'
    except (ValueError, TypeError, IndexError, KeyError, AttributeError):
        return record
    if not row['pass']:
        return record
    for label in ('result', 'wrongId', 'wrongResult'):
        row, payload = run(label, continuation(slug, request, call_id, nonce, label))
        if label == 'result':
            try:
                row['pass'] = row['http'] == 200 and text_result(slug, payload) == 'fixture-ok:' + nonce
            except (TypeError, ValueError, KeyError, AttributeError, IndexError):
                row['pass'] = False
        else:
            row['pass'] = row['http'] == 400 and row['errorCode'] == 'invalid_tool_result'
    return record
