"""场景 3 接口验收主线：同一协议、同一上游、只执行获选能力。"""
from uuid import uuid4

from .closure_cases import reasoning_probe, versions
from .expanded_cases import Case, content_cases
from .expanded_probe import call, marker, probe_tools
from .feature_fixture_probe import apply_schema, body_for, digest, image_content, png, user
from .tool_fixture_provision import SPECS

CAPABILITIES = ('tools', 'reasoning', 'structured', 'png')
HEADER_SCENARIOS = ('json', 'sse', 'parameter', 'limited', 'quota')


def core_cases(slug, version, model):
    limit = {'chat': 'max_completion_tokens', 'responses': 'max_output_tokens', 'messages': 'max_tokens'}[slug]
    fields = {limit: 128}
    # 新 Messages 版本不把旧采样参数当作正例。
    sampling = slug != 'messages' or version == '2023-06-01'
    if sampling:
        fields['temperature'] = 0.4
    for name, stream in (('json_explicit', False), ('sse_explicit', True), ('stream_omitted', None)):
        nonce = uuid4().hex
        purpose = 'expand-params'
        body = {**body_for(slug, model, marker(purpose, nonce)), **fields}
        expected = {**fields, 'stream': '[absent]' if stream is None else stream}
        if stream is None:
            del body['stream']
        else:
            body['stream'] = stream
        if stream and slug == 'chat':
            body['stream_options'] = {'include_usage': True}
            expected['stream_options.include_usage'] = True
        yield nonce, Case(name, purpose, body, expected, usage=stream is True and slug == 'chat')
    if sampling:
        nonce = uuid4().hex
        purpose = 'expand-params'
        body = {**body_for(slug, model, marker(purpose, nonce)), 'temperature': None}
        expected = {'temperature': '[null]'}
        if slug in ('chat', 'responses'):
            body['parallel_tool_calls'] = None
            expected['parallel_tool_calls'] = '[null]'
        yield nonce, Case('explicit_null', purpose, body, expected)


def representative(client, origin, key, targets, capabilities):
    for slug, spec in SPECS.items():
        for version in versions(slug):
            for side in ('direct', 'gateway'):
                model = spec.model if side == 'direct' else targets[slug]['model']
                def run(suite, nonce, case):
                    result, _ = call(client, slug, version, case, nonce, side, origin, key)
                    return {**result, 'suite': suite}
                for nonce, case in core_cases(slug, version, model):
                    yield run('body', nonce, case)
                # 保留 Responses 原生截断终态对照：非流式为基线，SSE 单独判定。
                if slug == 'responses':
                    for stream in (False, True):
                        nonce = uuid4().hex
                        purpose = 'expand-terminal-cut'
                        body = body_for(slug, model, marker(purpose, nonce))
                        body['stream'] = stream
                        yield run('terminal', nonce, Case('sse_incomplete' if stream else 'json_incomplete', purpose, body))
                if 'tools' in capabilities:
                    for row in probe_tools(client, slug, version, side, origin, key, model,
                                           matrix={'json': ('reversed',), 'sse': ('reversed', 'duplicate')}, compare_chat_null=True):
                        yield {**row, 'suite': 'tools'}
                if 'structured' in capabilities:
                    nonce = uuid4().hex
                    for case in content_cases(slug, model, lambda purpose: marker(purpose, nonce)):
                        if case.scenario != 'expand-schema':
                            break
                        yield run('structured', nonce, case)
                        nonce = uuid4().hex
                if 'png' in capabilities:
                    nonce = uuid4().hex
                    purpose = 'expand-inline-png'
                    body = body_for(slug, model, image_content(slug, marker(purpose, nonce), False))
                    yield run('png', nonce, Case('inline_png', purpose, body, {'imageSha256': digest(png())}))


def reasoning_comparison(client, origin, key, targets):
    for row in targets:
        slug = row['protocol']
        if row['status'] != 'pass':
            yield {**row, 'suite': 'reasoning-preflight', 'status': 'blocked'}
            continue
        for side, model in (('direct', SPECS[slug].model), ('gateway', row['model'])):
            yield from reasoning_probe(client, origin, key, slug, True, model, entry=side, compact=True)


def full_content(client, origin, key, targets):
    for slug, spec in SPECS.items():
        for version in versions(slug):
            for side in ('direct', 'gateway'):
                model = spec.model if side == 'direct' else targets[slug]['model']
                def run(suite, nonce, case):
                    result, _ = call(client, slug, version, case, nonce, side, origin, key)
                    return {**result, 'suite': suite}
                paths = {'chat': ('response_format.json_schema.schema', 'messages[0].content[1].image_url.url'),
                         'responses': ('text.format.schema', 'input[0].content[1].image_url'),
                         'messages': ('output_config.format.schema', 'messages[0].content[1].source')}
                schema_path, png_path = paths[slug]
                for invalid in (False, True):
                    nonce = uuid4().hex
                    purpose = 'expand-basic-schema'
                    body = body_for(slug, model, marker(purpose, nonce))
                    apply_schema(slug, body, invalid)
                    case = Case('legacy_schema_json_invalid' if invalid else 'legacy_schema_json',
                                purpose, body, {'schemaMatched': not invalid}, schema_path if invalid else None)
                    yield run('structured', nonce, case)
                nonce = uuid4().hex
                purpose = 'expand-inline-png'
                body = body_for(slug, model, image_content(slug, marker(purpose, nonce), True))
                yield run('png', nonce, Case('inline_png_wrong_mime', purpose, body,
                                             {'imageSha256': '[absent]'}, png_path))
                if slug != 'responses':
                    yield from history_round_trip(run, slug, version, side, model)


def history_round_trip(run, slug, version, side, model):
    nonce = uuid4().hex
    purpose = 'expand-history-start'
    initial = body_for(slug, model, marker(purpose, nonce))
    first = run('history', nonce, Case('history_initial', purpose, initial))
    yield first
    purpose = 'expand-history-replay'
    if first.get('clientCheck'):
        final = body_for(slug, model, marker(purpose, nonce))
        final['messages'] = [initial['messages'][0], {'role': 'assistant', 'content': 'expanded-ok:' + nonce},
                             user(marker(purpose, nonce))]
        yield run('history', nonce, Case('history_replay', purpose, final, {'historyMatched': True}))
    else:
        yield {'suite': 'history', 'scenario': purpose, 'case': 'history_replay', 'protocol': slug, 'version': version,
               'entry': side, 'status': 'blocked', 'reason': 'initial_history_response_not_verified'}
    nonce = uuid4().hex
    missing = body_for(slug, model, marker(purpose, nonce))
    yield run('history', nonce, Case('history_missing', purpose, missing, {'historyMatched': False}, 'messages'))
