"""独立的 Header 用例：发包、对账和判定分离，报告只保存白名单。"""
import json
import re
from collections import defaultdict
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.request import Request
from uuid import uuid4

from .gateway import OPENER
from .tool_fixture_provision import SPECS

SCENARIOS = {'json': 200, 'sse': 200, 'reject': 400, 'parameter': 400, 'limited': 429, 'quota': 429, 'fault': 503}
CASE_COUNT = len(SCENARIOS) * (len(SPECS) + 1)  # Messages 增测一个请求版本。
EVIDENCE_MARK = 'HEADER_FIXTURE_EVIDENCE '
CACHE_DIRECTIVE = r'(?:no-cache|no-store|must-revalidate|private|public|max-age=\d{1,9})'


def headers_for(nonce, scenario, version):
    headers = {'Content-Type': 'application/json',
               'Accept': 'application/json' if scenario == 'json' else 'text/event-stream',
               'X-Contract-Probe': 'probe-' + nonce,
               'X-Agione-Contract-Probe': 'probe-' + nonce}
    if version:
        headers.update({'anthropic-version': version, 'anthropic-beta': 'header-contract-2026-12-26'})
    return headers


def request_body(slug, model, scenario, nonce):
    prompt = f'header-fixture:{scenario}:{nonce}'
    body = {'model': model, 'stream': scenario != 'json'}
    if scenario == 'parameter':
        body['temperature'] = 0.4  # 用有效入参通过入口校验，由 Mock 模拟上游拒绝此字段。
    if slug == 'responses':
        return {**body, 'input': prompt, 'max_output_tokens': 128}
    limit = 'max_tokens' if slug == 'messages' else 'max_completion_tokens'
    return {**body, 'messages': [{'role': 'user', 'content': prompt}], limit: 128}


def response_snapshot(response, secrets):
    values = {}
    for name in ('x-request-id', 'request-id', 'requestid'):
        value = response.headers.get(name)
        if value:
            values[name] = value if re.fullmatch(r'[A-Za-z0-9._:-]{1,128}', value) and not any(s in value for s in secrets) else '[other]'
    for name, pattern in {'content-type': r'application/json|text/event-stream',
                          'cache-control': rf'{CACHE_DIRECTIVE}(?:,\s*{CACHE_DIRECTIVE})*',
                          'retry-after': r'\d{1,9}', 'x-should-retry': r'true|false',
                          'x-ratelimit-limit-requests': r'\d{1,9}',
                          'anthropic-ratelimit-requests-limit': r'\d{1,9}'}.items():
        value = response.headers.get(name)
        if value:
            if name == 'content-type':
                value = value.split(';', 1)[0].strip().lower()
            elif name == 'cache-control':
                value = value.lower()
            values[name] = value if re.fullmatch(pattern, value) and not any(s in value for s in secrets) else '[other]'
    return values


def error_snapshot(data):
    try:
        error = json.loads(data).get('error')
    except (ValueError, AttributeError):
        return {}
    if not isinstance(error, dict):
        return {}
    code = error.get('code')
    path = error.get('param')
    message = error.get('message')
    return {
        'code': code if code in ('invalid_value', 'model_unavailable', 'provider_invalid_request', 'SetLimitExceeded',
                                 'model_service_rate_limited', 'rate_limit_exceeded', 'service_unavailable') else None,
        'param': path if path in ('model', 'temperature') else None,
        'mentionsTemperature': isinstance(message, str) and re.search(r'\btemperature\b', message, re.I) is not None,
    }


def invoke(url, headers, body, secrets):
    request = Request(url, headers=headers, data=json.dumps(body).encode(), method='POST')
    try:
        try:
            response = OPENER.open(request, timeout=18)
        except HTTPError as exc:
            response = exc
        with response:
            headers = response_snapshot(response, secrets)
            # 成功流读至终止，防止读到握手后主动断开并污染下一条调用。
            data = response.read(256 * 1024 + 1)
            out = {'http': response.code, 'headers': headers, 'sseData': b'\ndata:' in b'\n' + data,
                   'truncated': len(data) > 256 * 1024}
            if response.code >= 400 and headers.get('content-type') == 'application/json' and not out['truncated']:
                out['error'] = error_snapshot(data)
            return out
    except (URLError, OSError, HTTPException) as exc:
        return {'transportError': type(exc).__name__, 'headers': {}}


def probe(client, targets, direct_base, upstream_key, *, scenarios=None):
    if upstream_key == client.model_key:
        raise ValueError('Caller and Mock upstream credentials must be distinct.')
    selected = tuple(SCENARIOS if scenarios is None else scenarios)
    if not selected or any(s not in SCENARIOS for s in selected) or len(set(selected)) != len(selected):
        raise ValueError('Expected a nonempty, unique list of known header scenarios.')
    results = []
    for slug, spec in SPECS.items():
        for version in (('2023-06-01', '2026-10-21') if slug == 'messages' else (None,)):
            for scenario in selected:
                case = {'protocol': slug, 'version': version, 'scenario': scenario}
                for entry in ('direct', 'gateway'):
                    nonce = uuid4().hex
                    sent = headers_for(nonce, scenario, version)
                    if entry == 'direct':
                        url = f'{direct_base.rstrip("/")}/mocker/{spec.code}{spec.agione_endpoint_path}'
                        auth = {'x-api-key': upstream_key} if slug == 'messages' else {'Authorization': 'Bearer ' + upstream_key}
                        model = spec.model
                    else:
                        url = client.inference_url(spec.agione_endpoint_path)
                        auth = client.inference_headers(spec.protocol)
                        model = targets[slug]['model']
                    result = invoke(url, {**auth, **sent}, request_body(slug, model, scenario, nonce),
                                    (upstream_key, client.model_key))
                    case[entry] = {'nonce': nonce, 'sent': sent, **result}
                results.append(case)
    return results


def parse_evidence(lines, nonces):
    found = defaultdict(list)
    for line in lines:
        if EVIDENCE_MARK not in line:
            continue
        try:
            row = json.loads(line.split(EVIDENCE_MARK, 1)[1])
        except ValueError:
            continue
        if isinstance(row, dict) and row.get('nonce') in nonces:
            found[row['nonce']].append(row)
    return found


def evaluate(case, evidence, *, text_rejection_is_bad_request=False):
    slug, scenario = case['protocol'], case['scenario']
    direct, gateway = case['direct'], case['gateway']
    rows = []
    # 独立历史专项可沿用已冻结口径；现行接口档显式采用文本请求拒绝契约。
    reject_http = 400 if text_rejection_is_bad_request else 502
    reject_code = 'provider_invalid_request' if text_rejection_is_bad_request else 'model_unavailable'

    def check(path, expected, actual, status=None):
        rows.append({'path': path, 'expected': expected, 'actual': actual,
                     'status': status or ('pass' if actual == expected else 'fail')})

    for entry, obs in (('direct', direct), ('gateway', gateway)):
        nonce, sent = obs['nonce'], obs['sent']
        matches = evidence.get(nonce, [])
        # 网关可能重试；逐条核对，不能只挑选一次符合预期的收包。
        valid = [m for m in matches if m.get('mockerCode') == SPECS[slug].code and m.get('scenario') == scenario]
        check(f'{entry}/mockReceipts', 'at least one matching receipt', len(valid),
              'pass' if valid and len(valid) == len(matches) else 'unverified')
        expected = {'contentType': sent['Content-Type'], 'accept': sent['Accept'],
                    'version': sent.get('anthropic-version', '[absent]'), 'beta': sent.get('anthropic-beta', '[absent]'),
                    'custom': sent['X-Contract-Probe'], 'platformHeaderPresent': entry == 'direct',
                    'upstreamCredentialPresent': True, 'unexpectedCredentialPresent': False}
        for index, item in enumerate(valid, 1):
            for field, value in expected.items():
                check(f'{entry}/mock/{index}/{field}', value, item.get(field))
        h = obs['headers']
        lookup = lambda *names: next((h[name] for name in names if name in h), None)
        media = 'text/event-stream' if scenario == 'sse' else 'application/json'
        prefix = f'{entry}/response'
        if 'http' not in obs:
            check(prefix, 'HTTP response', obs.get('transportError'), 'blocked')
            continue
        check(f'{prefix}/content-type', media, h.get('content-type'))
        if scenario in ('reject', 'parameter', 'quota'):
            check(f'{prefix}/no-sse-handshake', False, obs.get('sseData'))
        err = obs.get('error', {})
        if scenario == 'parameter':
            if slug == 'messages':
                check(f'{prefix}/error/mentionsTemperature', True, err.get('mentionsTemperature'))
                check(f'{prefix}/error/param', None, err.get('param'))
            else:
                check(f'{prefix}/error/param', 'temperature', err.get('param'))
            if entry == 'gateway':
                check(f'{prefix}/error/code', 'provider_invalid_request', err.get('code'))
        if scenario == 'sse':
            check(f'{prefix}/sse-data', True, obs['sseData'] and not obs['truncated'])
            cache = h.get('cache-control', '')
            directives = {item.strip() for item in cache.split(',')}
            compliant = bool({'no-cache', 'no-store'} & directives) and 'public' not in directives
            check(f'{prefix}/cache-control', 'no-cache or no-store, not public', cache or None,
                  'pass' if compliant else 'fail')
        rid = lookup('request-id', 'x-request-id', 'requestid')
        if entry == 'direct':
            check(f'{prefix}/http', SCENARIOS[scenario], obs['http'])
            check(f'{prefix}/request-id', 'mock-' + nonce, rid)
            check(f'{prefix}/retry-after', '30' if scenario in ('limited', 'quota') else None, h.get('retry-after'))
            check(f'{prefix}/x-should-retry', {'reject': 'false', 'parameter': 'false', 'limited': 'true',
                                            'fault': 'true'}.get(scenario), h.get('x-should-retry'))
            if scenario == 'quota':
                check(f'{prefix}/error/code', 'SetLimitExceeded', err.get('code'))
            check(f'{prefix}/rate-limit', '77', lookup('x-ratelimit-limit-requests', 'anthropic-ratelimit-requests-limit'))
        else:
            if scenario != 'fault':
                check(f'{prefix}/http', reject_http if scenario == 'reject' else SCENARIOS[scenario], obs['http'])
            else:
                check(f'{prefix}/http-error', True, 500 <= obs['http'] < 600)
            check(f'{prefix}/gateway-request-id', True, bool(rid and rid != '[other]' and rid != 'mock-' + nonce))
            check(f'{prefix}/retry-after', '30' if scenario == 'limited' else None, h.get('retry-after'))
            check(f'{prefix}/x-should-retry', 'false' if scenario == 'quota' else None, h.get('x-should-retry'))
            if scenario == 'reject':
                check(f'{prefix}/error/code', reject_code, err.get('code'))
            if scenario == 'quota':
                check(f'{prefix}/error/code', 'model_service_rate_limited', err.get('code'))
            check(f'{prefix}/rate-limit', 'no frozen external contract', lookup('x-ratelimit-limit-requests', 'anthropic-ratelimit-requests-limit'), 'observed')
            if scenario != 'sse':
                check(f'{prefix}/cache-control', 'no frozen non-SSE contract', h.get('cache-control'), 'observed')
    return {**case, 'assertions': rows}
