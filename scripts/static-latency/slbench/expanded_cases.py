"""场景 3 增量矩阵；所有媒体、工具和会话标记均为合成数据。"""
from __future__ import annotations

from dataclasses import dataclass, field

from .feature_fixture_probe import apply_schema, body_for, user

NESTED = {'type': 'object', 'properties': {'result': {'type': 'object', 'properties': {
    'scores': {'type': 'array', 'items': {'type': 'integer'}}}, 'required': ['scores'],
    'additionalProperties': False}}, 'required': ['result'], 'additionalProperties': False}
MEDIA = 'https://scene3.invalid/fixture.png'
DOCUMENT = 'data:text/plain;base64,c2NlbmUzLWRvY3VtZW50'
AUDIO = 'UklGRiYAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQIAAACAgA=='


@dataclass(frozen=True)
class Case:
    name: str
    scenario: str
    body: dict
    expected: dict = field(default_factory=dict)
    error: str | None = None
    usage: bool = False
    error_http: int = 400
    public_path: bool = True


def parameter_cases(slug, version):
    common = [('default', {}, None), ('wrong_type', {'top_p': 'bad-type'}, 'top_p'),
              ('out_of_range', {'top_p': 2.5}, 'top_p')]
    # 新版的旧采样参数不作为模型可用性正例；无额外上游假设，只验证网关收包。
    if slug == 'messages' and version == '2026-10-21':
        common = [('default', {}, None)]
    else:
        common.append(('sampling', {'top_p': 0.5}, None))
    if slug == 'messages':
        common.append(('stop_sequences', {'stop_sequences': ['scene3-stop']}, None))
        if version == '2023-06-01':
            common.append(('top_k', {'top_k': 20}, None))
    elif slug == 'chat':
        common.extend([('stop', {'stop': ['scene3-stop']}, None), ('logprobs', {'logprobs': True, 'top_logprobs': 2}, None),
                       ('stream_options_without_stream', {'stream_options': {'include_usage': True}}, 'stream_options'),
                       ('stream_options_usage', {'stream': True, 'stream_options': {'include_usage': True}}, None)])
    else:
        common.append(('logprobs', {'top_logprobs': 2, 'include': ['message.output_text.logprobs']}, None))
    for name, fields, error in common:
        def project(fields):
            return {('stream_options.include_usage' if key == 'stream_options' else key):
                    (value['include_usage'] if key == 'stream_options' else value) for key, value in fields.items()}
        yield name, fields, project(fields), error


def content_cases(slug, model, make_marker):
    schema_path = {'chat': 'response_format.json_schema.schema', 'responses': 'text.format.schema',
                   'messages': 'output_config.format.schema'}[slug]
    for invalid in (False, True):
        body = body_for(slug, model, make_marker('expand-schema'))
        apply_schema(slug, body, False)
        slot = {'chat': lambda: body['response_format']['json_schema'], 'responses': lambda: body['text']['format'],
                'messages': lambda: body['output_config']['format']}[slug]()
        slot['schema'] = {**NESTED, 'required': []} if invalid else NESTED
        body['stream'] = not invalid
        yield Case('nested_schema_invalid' if invalid else 'nested_schema_sse', 'expand-schema', body,
                   {'matched': not invalid}, schema_path if invalid else None)
    if slug == 'chat':
        image = {'type': 'image_url', 'image_url': {'url': MEDIA}}
        file = {'type': 'file', 'file': {'filename': 'scene3.txt', 'file_data': DOCUMENT}}
    elif slug == 'responses':
        image = {'type': 'input_image', 'image_url': MEDIA, 'detail': 'low'}
        file = {'type': 'input_file', 'filename': 'scene3.txt', 'file_data': DOCUMENT}
    else:
        image = {'type': 'image', 'source': {'type': 'url', 'url': MEDIA}}
        file = {'type': 'document', 'source': {'type': 'text', 'media_type': 'text/plain', 'data': 'scene3-document'}}
    cases = [('image_url', 'expand-image-url', image), ('inline_document', 'expand-file', file)]
    if slug == 'chat':
        cases.append(('inline_wav', 'expand-audio', {'type': 'input_audio', 'input_audio': {'format': 'wav', 'data': AUDIO}}))
    for name, purpose, part in cases:
        prompt = {'type': 'input_text' if slug == 'responses' else 'text', 'text': make_marker(purpose)}
        yield Case(name, purpose, body_for(slug, model, [prompt, part]), {'matched': True})


def tool_request(slug, model, marker):
    body = body_for(slug, model, marker)
    schema = {'type': 'object', 'properties': {'key': {'type': 'string'}}, 'required': ['key']}
    functions = [{'name': 'scene3_' + name, 'parameters': schema} for name in ('alpha', 'beta')]
    if slug == 'chat':
        body['tools'] = [{'type': 'function', 'function': f} for f in functions]
    elif slug == 'responses':
        body['tools'] = [{'type': 'function', **f} for f in functions]
    else:
        body['tools'] = [{'name': f['name'], 'input_schema': schema} for f in functions]
    return body


def tool_continuation(slug, model, marker, initial, calls, ordering, *, chat_content=''):
    chosen = list(reversed(calls)) if ordering == 'reversed' else [calls[0]] * 2 if ordering == 'duplicate' else [calls[0]]
    body = body_for(slug, model, marker)
    if slug == 'chat':
        results = [{'role': 'tool', 'tool_call_id': c['id'], 'content': c['function']['name']} for c in chosen]
        body['messages'] = [initial['messages'][0], {'role': 'assistant', 'content': chat_content, 'tool_calls': calls},
                            *results, user(marker)]
    elif slug == 'responses':
        results = [{'type': 'function_call_output', 'call_id': c['call_id'], 'output': c['name']} for c in chosen]
        body['input'] = [user(initial['input']), *calls, *results, user(marker)]
    else:
        results = [{'type': 'tool_result', 'tool_use_id': c['id'], 'content': c['name']} for c in chosen]
        body['messages'] = [initial['messages'][0], {'role': 'assistant', 'content': calls},
                            user([*results, {'type': 'text', 'text': marker}])]
    return body
