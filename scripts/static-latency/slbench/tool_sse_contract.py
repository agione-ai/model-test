"""按协议检查合成工具 SSE 的结束、调用载荷与 Responses item 对账。"""
import json
import re


def events(raw):
    for block in re.split(r'\r?\n\r?\n', raw.decode('utf-8', errors='replace')):
        text = '\n'.join(line[5:].lstrip(' ') for line in block.splitlines() if line.startswith('data:'))
        if text == '[DONE]':
            yield {'type': '[DONE]'}
        elif text:
            try:
                obj = json.loads(text)
                if isinstance(obj, dict):
                    yield obj
            except ValueError:
                yield {'type': '[invalid-json]'}


def check_stream(slug, phase, nonce, frames):
    tool_id = 'call_fixture_' + nonce
    marker = 'fixture-ok:' + nonce
    kinds = [obj.get('type') for obj in frames]
    if not frames or '[invalid-json]' in kinds:
        return {'validFrames': False}
    # 网关可能追加 Chat 风格哨兵。记录该包装变化，但不要当成带序号的 Responses 事件。
    if slug != 'chat' and kinds[-1] == '[DONE]':
        frames, kinds = frames[:-1], kinds[:-1]
    if not frames:
        return {'validFrames': False}
    if slug == 'responses':
        completed = [f for f in frames if f.get('type') == 'response.completed']
        output = completed[0].get('response', {}).get('output', []) if len(completed) == 1 else []
        sequence = [obj.get('sequence_number') for obj in frames]
        done = [f for f in frames if f.get('type') == 'response.output_item.done']
        indexes = [f.get('output_index') for f in done]
        parts = [f for f in frames if f.get('type') == 'response.content_part.done']
        call = [i for i in output if i.get('type') == 'function_call']
        text = [c for i in output if i.get('type') == 'message' for c in i.get('content', []) if c.get('type') == 'output_text']
        return {'completed': kinds[-1] == 'response.completed' and len(completed) == 1,
                'sequence': all(type(n) is int for n in sequence) and all(a < b for a, b in zip(sequence, sequence[1:])),
                'items': bool(output) and indexes == list(range(len(output))) and [f.get('item') for f in done] == output,
                'payload': (len(call) == 1 and call[0].get('call_id') == tool_id and call[0].get('name') == 'contract_lookup'
                            and json_object(call[0].get('arguments')) == {'nonce': nonce}) if phase == 'call' else
                (not call and [c.get('text') for c in text] == [marker] and len(parts) == 1
                 and parts[0].get('output_index') == 0 and parts[0].get('content_index') == 0
                 and parts[0].get('item_id') == output[0].get('id') and parts[0].get('part') == text[0])}
    if slug == 'chat':
        choices = [c for f in frames for c in f.get('choices', [])]
        deltas = [c.get('delta', {}) for c in choices]
        calls = [c for d in deltas for c in d.get('tool_calls', [])]
        functions = [c.get('function', {}) for c in calls]
        finish = [c['finish_reason'] for c in choices if c.get('finish_reason')]
        return {'completed': kinds[-1] == '[DONE]' and finish == ['tool_calls' if phase == 'call' else 'stop'],
                'payload': (any(c.get('id') == tool_id for c in calls)
                            and ''.join(f.get('name', '') for f in functions) == 'contract_lookup'
                            and json_object(''.join(f.get('arguments', '') for f in functions)) == {'nonce': nonce})
                if phase == 'call' else (not calls and ''.join(d.get('content') or '' for d in deltas) == marker)}
    blocks = [f.get('content_block', {}) for f in frames if f.get('type') == 'content_block_start']
    deltas = [f.get('delta', {}) for f in frames if f.get('type') == 'content_block_delta']
    calls = [b for b in blocks if b.get('type') == 'tool_use']
    finish = [f.get('delta', {}).get('stop_reason') for f in frames if f.get('type') == 'message_delta']
    arguments = ''.join(d.get('partial_json', '') for d in deltas)
    text = ''.join(b.get('text') or '' for b in blocks) + ''.join(d.get('text') or '' for d in deltas)
    return {'completed': kinds[-1] == 'message_stop' and finish == ['tool_use' if phase == 'call' else 'end_turn'],
            'payload': (len(calls) == 1 and calls[0].get('id') == tool_id and calls[0].get('name') == 'contract_lookup'
                        and (json_object(arguments) if arguments else calls[0].get('input')) == {'nonce': nonce})
            if phase == 'call' else (not calls and text == marker)}


def json_object(text):
    try:
        return json.loads(text)
    except (ValueError, TypeError):
        return None
