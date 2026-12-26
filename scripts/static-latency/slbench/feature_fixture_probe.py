"""人工合成功能契约；此模块不访问真实上游与远程图片地址。"""
import base64
import hashlib
import json
import struct
import zlib
from uuid import uuid4

from .tool_fixture_probe import invoke, text_result

SCHEMA = {'type': 'object', 'properties': {'nonce': {'type': 'string'}, 'ok': {'type': 'boolean'}},
          'required': ['nonce', 'ok'], 'additionalProperties': False}


def digest(value):
    return hashlib.sha256(value.encode() if isinstance(value, str) else value).hexdigest()


def png():
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 1, 1, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(b'\x00\xc0\x10\x80')) + chunk(b'IEND', b''))


def user(content):
    return {'role': 'user', 'content': content}


def body_for(slug, model, content):
    base = {'model': model, 'stream': False}
    if slug == 'chat':
        return {**base, 'max_completion_tokens': 128, 'messages': [user(content)]}
    if slug == 'responses':
        return {**base, 'max_output_tokens': 128, 'input': content if isinstance(content, str) else [user(content)]}
    return {**base, 'max_tokens': 128, 'messages': [user(content)]}


def apply_schema(slug, body, invalid):
    schema = {**SCHEMA, 'required': ['nonce']} if invalid else SCHEMA
    fmt = {'type': 'json_schema', 'name': 'fixture_schema', 'strict': True, 'schema': schema}
    if slug == 'chat':
        body['response_format'] = {'type': 'json_schema', 'json_schema': {k: v for k, v in fmt.items() if k != 'type'}}
    elif slug == 'responses':
        body['text'] = {'format': fmt}
    else:
        body['output_config'] = {'format': {'type': 'json_schema', 'schema': schema}}


def image_content(slug, marker, invalid):
    data = base64.b64encode(png()).decode()
    media = 'image/jpeg' if invalid else 'image/png'
    uri = f'data:{media};base64,{data}'
    if slug == 'chat':
        return [{'type': 'text', 'text': marker}, {'type': 'image_url', 'image_url': {'url': uri}}]
    if slug == 'responses':
        return [{'type': 'input_text', 'text': marker}, {'type': 'input_image', 'image_url': uri}]
    return [{'type': 'text', 'text': marker}, {'type': 'image', 'source': {'type': 'base64', 'media_type': media, 'data': data}}]


def usage_for(slug, payload):
    usage = payload.get('usage') or {}
    if slug == 'chat':
        return (usage.get('prompt_tokens_details') or {}).get('cached_tokens'), None
    if slug == 'responses':
        return (usage.get('input_tokens_details') or {}).get('cached_tokens'), None
    return usage.get('cache_read_input_tokens'), usage.get('cache_creation_input_tokens')


def probe(client, slug, model, version):
    rows = []

    def send(scenario, label, build, positive=True, expected=None):
        nonce = uuid4().hex
        marker = f'feature-fixture:{scenario}:{nonce}'
        body = build(marker)
        info, payload = invoke(client, slug, body, version)
        out = None
        try:
            if info['http'] == 200:
                out = text_result(slug, payload)
            if not positive:
                ok = info['http'] == 400
            elif scenario == 'schema':
                parsed = json.loads(out)
                ok = parsed == {'nonce': nonce, 'ok': True} and parsed['ok'] is True
            elif scenario == 'cache':
                hit = label == 'repeat'
                read, creation = usage_for(slug, payload)
                ok = info['http'] == 200 and out == 'feature-cache:' + nonce and read == (128 if hit else 0)
                if slug == 'messages': ok = ok and creation == (0 if hit else 128)
                info['cacheRead'], info['cacheCreation'] = read, creation
            elif expected:
                ok = info['http'] == 200 and out == expected
            else:
                response_prefix = {'image': 'fixture-image:', 'state-write': 'feature-state:'}[scenario]
                ok = info['http'] == 200 and out == response_prefix + nonce
        except (ValueError, IndexError, TypeError, KeyError, AttributeError):
            ok = False
        row = {'protocol': slug, 'version': version if slug == 'messages' else None, 'scenario': scenario,
               'case': label, 'nonce': nonce, 'expectedSuccess': positive, 'passed': ok,
               'fixtureOutput': out, **info}
        # 上报摘要而不是整个请求，图片与长前缀均不落盘。
        if scenario == 'image': row['sentSha256'] = digest(png())
        rows.append(row)
        return row, payload

    def schema(marker, invalid=False):
        body = body_for(slug, model, marker)
        apply_schema(slug, body, invalid)
        return body

    send('schema', 'valid', schema)
    send('schema', 'invalid_shape', lambda marker: schema(marker, True), positive=False)
    send('image', 'png', lambda marker: body_for(slug, model, image_content(slug, marker, False)))
    send('image', 'wrong_mime', lambda marker: body_for(slug, model, image_content(slug, marker, True)), positive=False)
    if slug == 'responses':
        for mode in ('previous_response_id', 'conversation'):
            conversation = 'conv_fixture_' + uuid4().hex

            def write(marker):
                body = {**body_for(slug, model, marker), 'store': True}
                if mode == 'conversation': body['conversation'] = {'id': conversation}
                return body

            initial, payload = send('state-write', mode, write)
            if mode == 'conversation':
                initial['sentReferenceSha256'] = digest(conversation)
            if not initial['passed']: continue
            reference = conversation if mode == 'conversation' else payload.get('id')

            def read(marker, wrong=False):
                ref = ('conv_fixture_' if mode == 'conversation' else 'resp_mock-') + uuid4().hex if wrong else reference
                body = body_for(slug, model, marker)
                body[mode] = {'id': ref} if mode == 'conversation' else ref
                return body

            read_case, _ = send('state-read', mode, read, expected='feature-recalled:' + initial['nonce'])
            if isinstance(reference, str): read_case['sentReferenceSha256'] = digest(reference)
            send('state-read', 'unknown_' + mode, lambda marker: read(marker, True), positive=False)
    else:
        initial_body = {}

        def write(marker):
            initial_body.update(body_for(slug, model, marker))
            return initial_body

        initial, _ = send('state-write', 'client_history', write)
        if initial['passed']:
            def read(marker):
                return {**body_for(slug, model, marker), 'messages': [*initial_body['messages'],
                        {'role': 'assistant', 'content': initial['fixtureOutput']}, user(marker)]}
            send('state-read', 'client_history', read, expected='feature-recalled:' + initial['nonce'])
            send('state-read', 'missing_client_history', lambda marker: body_for(slug, model, marker), positive=False)
    prefix = 'feature-cache-prefix:' + uuid4().hex
    changed = 'feature-cache-prefix:' + uuid4().hex
    key = 'feature-cache-key:' + uuid4().hex

    def cache(marker, use_prefix):
        body = body_for(slug, model, marker)
        if slug == 'messages':
            body['system'] = [{'type': 'text', 'text': use_prefix, 'cache_control': {'type': 'ephemeral'}}]
        else:
            body['prompt_cache_key'] = key
            role = 'developer' if slug == 'responses' else 'system'
            body['input' if slug == 'responses' else 'messages'] = [{'role': role, 'content': use_prefix}, user(marker)]
        return body

    for case, use_prefix in [('cold', prefix), ('repeat', prefix), ('changed_prefix', changed)]:
        row, _ = send('cache', case, lambda marker: cache(marker, use_prefix))
        row['sentPrefixSha256'] = digest(use_prefix)
        row['sentCacheKeySha256'] = digest('ephemeral' if slug == 'messages' else key)
    return rows
