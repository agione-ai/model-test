"""接口对照仅接受已确认的出站形态变化；不放宽响应、错误路径或 SSE 终态。"""
import re

POLICY = 'interface-acceptance-v3'
ROOT_CHECK = re.compile(r'(?:/|mock/\d+/)([a-z_]+)')
MESSAGES_VERSIONS = {'2023-06-01', '2026-10-21'}
EXPECTED_STREAM_DEFAULT = 'omitted_stream_defaults_to_non_stream'


def observe_request_shapes(raw, result):
    """忽略设计内的默认流模式；其他明确允许的出站形态仍单列观测。"""
    if raw.get('entry') != 'gateway' or result['status'] != 'fail' or raw.get('http') != 200:
        return
    media = (raw.get('headers') or {}).get('content-type') if raw.get('legacy') else raw.get('contentType')
    assertions = []
    observed = False
    for check in result['checks']:
        rule = _accepted_shape(raw, check, media)
        if rule == EXPECTED_STREAM_DEFAULT:
            # 保留原始发包与收包证据，不在验收中单列设计内的默认化。
            continue
        if rule:
            result['observations'].append({**check, 'rule': rule})
            observed = True
        else:
            assertions.append(check)
    if len(assertions) < len(result['checks']):
        result['checks'] = assertions
        result['status'] = 'fail' if assertions else 'observed' if observed else 'pass'


def _accepted_shape(raw, check, media):
    match = ROOT_CHECK.fullmatch(check['path'])
    if not match:
        return None
    field = match[1]
    expected, actual = check.get('expected'), check.get('actual')
    if raw.get('legacy'):
        sent = raw.get('sent') or {}
        omitted = field not in sent
        explicit_null = not omitted and sent[field] is None
    else:
        sent = raw.get('expected') or {}
        omitted = sent.get(field) == '[absent]'
        explicit_null = sent.get(field) == '[null]'
    if field == 'stream' and expected == '[absent]' and actual is False and omitted and media == 'application/json':
        return EXPECTED_STREAM_DEFAULT
    known_probe = ((raw.get('protocol'), field) == ('chat', 'parallel_tool_calls') or
                   (raw.get('protocol'), field) == ('messages', 'temperature') and raw.get('version') in MESSAGES_VERSIONS)
    if known_probe and explicit_null and expected in (None, '[null]') and actual == '[absent]':
        return 'nonstandard_nullable_input_omitted'
    return None
