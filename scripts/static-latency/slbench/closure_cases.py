"""尚未闭环的隔离用例，含按独立发布开关选择的思考模式矩阵。"""
from uuid import uuid4

from .expanded_cases import Case
from .expanded_probe import call, marker
from .feature_fixture_probe import apply_schema, body_for, user
from .tool_fixture_provision import SPECS


def versions(slug):
    return ('2023-06-01', '2026-10-21') if slug == 'messages' else (None,)


def request(slug, model, purpose, nonce, fields):
    return {**body_for(slug, model, marker(purpose, nonce)), **fields}


def closure_probe(client, origin, key, targets):
    for slug, spec in SPECS.items():
        for version in versions(slug):
            for entry in ('direct', 'gateway'):
                model = spec.model if entry == 'direct' else targets[slug]['model']
                for terminal in ('cut', 'refusal'):
                    for stream in (False, True):
                        nonce = uuid4().hex
                        purpose = 'expand-terminal-' + terminal
                        body = request(slug, model, purpose, nonce, {'stream': stream})
                        apply_schema(slug, body, False)
                        case = Case('sse_' + terminal if stream else 'json_' + terminal, purpose, body)
                        yield {**call(client, slug, version, case, nonce, entry, origin, key)[0], 'suite': 'terminal'}
                if slug != 'messages':
                    continue
                for label, purpose, path in (
                    ('parent_path', 'expand-schema-path', 'output_config.format'),
                    ('schema_path_regression', 'expand-schema', 'output_config.format.schema'),
                    ('nonexistent_path', 'expand-schema-unknown', 'output_config.format.scene3_missing'),
                ):
                    nonce = uuid4().hex
                    body = request(slug, model, purpose, nonce, {})
                    apply_schema(slug, body, False)
                    # 有效 JSON Schema 但与合成契约不符：保留既有异常作为回归基线，不重写预期。
                    body['output_config']['format']['schema']['required'] = []
                    expected = {'matched': False} if label == 'schema_path_regression' else {'parentPresent': True, 'unknownPresent': False}
                    hidden = label == 'nonexistent_path' and entry == 'gateway'
                    c = Case(label, purpose, body, expected, path, error_http=502 if hidden else 400, public_path=not hidden)
                    yield {**call(client, slug, version, c, nonce, entry, origin, key)[0], 'suite': 'schema-error-attribution'}


def reasoning_cases(slug, version):
    if slug == 'chat':
        path = 'reasoning_effort'
        good, expected, bad = {'reasoning_effort': 'low'}, {path: 'low'}, {'reasoning_effort': 'bad-effort'}
        off = {path: 'none'}
    elif slug == 'responses':
        path = 'reasoning.effort'
        good = {'reasoning': {'effort': 'low', 'summary': 'concise'}}
        expected, bad = {path: 'low', 'reasoning.summary': 'concise'}, {'reasoning': {'effort': 'bad-effort'}}
        off = {path: 'none', 'reasoning.summary': '[absent]'}
    else:
        path = 'output_config.effort'
        old = version == '2023-06-01'
        thinking = {'type': 'enabled', 'budget_tokens': 1024} if old else {'type': 'adaptive'}
        good = {'thinking': thinking, 'output_config': {'effort': 'high'}}
        expected = {path: 'high', 'thinking.type': thinking['type'], 'thinking.budget_tokens': 1024 if old else '[absent]'}
        bad = {'output_config': {'effort': 'bad-effort'}}
        off = {path: 'high', 'thinking.type': 'disabled', 'thinking.budget_tokens': '[absent]'}
    return path, good, expected, bad, off


def reasoning_probe(client, origin, key, slug, enabled, model, entry='gateway', *, compact=False):
    for version in versions(slug):
        path, good, expected, bad, off = reasoning_cases(slug, version)
        absent = {k: '[absent]' for k in expected}
        variants = [('enabled_or_disabled_explicit', 'expand-reason', good, expected if enabled else off, None)]
        if enabled:
            variants.extend([('omitted', 'expand-reason', {}, absent, None),
                             ('invalid_effort', 'expand-reason', bad, {path: 'bad-effort'}, path)])
            if not compact:
                variants.append(('synthetic_upstream_reject', 'expand-reason-unsupported', good, expected, path))
            if not compact and (slug, version) != ('messages', '2026-10-21'):
                variants.append(('sampling_combo', 'expand-reason', {**good, 'top_p': 0.4}, {**expected, 'top_p': 0.4}, None))
            if slug == 'messages' and version == '2023-06-01':
                variants.append(('invalid_budget', 'expand-reason', {'thinking': {'type': 'enabled', 'budget_tokens': 0}},
                                 {'thinking.type': 'enabled', 'thinking.budget_tokens': 0}, 'thinking.budget_tokens'))
        for name, purpose, fields, checks, error in variants:
            nonce = uuid4().hex
            body = request(slug, model, purpose, nonce, fields)
            if slug == 'messages' and body.get('thinking', {}).get('type') == 'enabled':
                body['max_tokens'] = 2048
            data = call(client, slug, version, Case(name, purpose, body, checks, error), nonce, entry, origin, key)[0]
            yield {**data, 'suite': 'reasoning-parameters', 'capabilityEnabled': enabled}
        if not enabled:
            continue
        for stream in (False, True):
            nonce = uuid4().hex
            purpose = 'expand-reason-wire'
            body = request(slug, model, purpose, nonce, {**good, 'stream': stream})
            expected_wire = dict(expected)
            schema = {'type': 'object', 'properties': {'key': {'type': 'string'}}}
            function = {'name': 'scene3_reason', 'parameters': schema}
            body['tools'] = ([{'type': 'function', 'function': function}] if slug == 'chat' else
                             [{'type': 'function', **function}] if slug == 'responses' else [{'name': 'scene3_reason', 'input_schema': schema}])
            expected_wire['toolCount'] = 1
            if slug == 'chat' and stream:
                body['stream_options'] = {'include_usage': True}
            if slug == 'responses':
                body['include'] = ['reasoning.encrypted_content']
                expected_wire['encryptedRequested'] = True
            if slug == 'messages' and version == '2023-06-01':
                body['max_tokens'] = 2048
            label = 'sse' if stream else 'json'
            first, replay = call(client, slug, version, Case(label + '_reasoning_response', purpose, body, expected_wire), nonce, entry, origin, key)
            yield {**first, 'suite': 'reasoning-wire', 'capabilityEnabled': enabled}
            if slug == 'chat' or compact and not stream:
                continue
            if not first.get('clientCheck'):
                yield {'case': label + '_opaque_round_trip', 'suite': 'reasoning-wire', 'status': 'blocked',
                       'reason': 'first_round_missing_expected_opaque_tool_payload', 'protocol': slug, 'version': version, 'entry': entry}
                continue
            continuation = dict(body)
            continuation['stream'] = False
            follow = marker('expand-reason-replay', nonce)
            if slug == 'responses':
                continuation['input'] = [user(body['input']), replay['reasoning'], replay['tool'],
                                         {'type': 'function_call_output', 'call_id': replay['tool']['call_id'], 'output': 'fixture-result'}, user(follow)]
            else:
                continuation['messages'] = [body['messages'][0], {'role': 'assistant', 'content': [replay['reasoning'], replay['tool']]},
                                            user([{'type': 'tool_result', 'tool_use_id': replay['tool']['id'], 'content': 'fixture-result'},
                                                  {'type': 'text', 'text': follow}])]
            c = Case(label + '_opaque_round_trip', 'expand-reason-replay', continuation, {'opaqueRetained': True, 'toolResultMatched': True})
            yield {**call(client, slug, version, c, nonce, entry, origin, key)[0], 'suite': 'reasoning-wire', 'capabilityEnabled': enabled}
