"""多工具 SSE 按协议事件和索引拼合，不按到达文本猜测 ID。"""
import json

from .tool_sse_contract import events


def tool_stream_payload(slug, raw):
    frames = list(events(raw))
    if not frames or any(f.get('type') == '[invalid-json]' for f in frames):
        return {}
    if slug == 'chat':
        if frames[-1].get('type') != '[DONE]':
            return {}
        choices = [c for f in frames for c in f.get('choices', [])]
        finish = [c['finish_reason'] for c in choices if c.get('finish_reason')]
        calls = {}
        for c in choices:
            for block in c.get('delta', {}).get('tool_calls', []):
                idx = block.get('index')
                if type(idx) is not int:
                    return {}
                call = calls.setdefault(idx, {'id': None, 'function': {'name': '', 'arguments': ''}})
                if block.get('id'):
                    if call['id'] and call['id'] != block['id']:
                        return {}
                    call['id'] = block['id']
                function = block.get('function', {})
                call['function']['name'] += function.get('name') or ''
                call['function']['arguments'] += function.get('arguments') or ''
        return {'choices': [{'finish_reason': 'tool_calls', 'message': {'tool_calls': [calls[0], calls[1]]}}]} if (
            finish == ['tool_calls'] and set(calls) == {0, 1}) else {}
    if frames[-1].get('type') == '[DONE]':
        frames.pop()
    if not frames:
        return {}
    if slug == 'responses':
        if frames[-1].get('type') != 'response.completed':
            return {}
        final = frames[-1].get('response', {})
        done_tools = [f.get('item') for f in frames if f.get('type') == 'response.output_item.done'
                      and f.get('item', {}).get('type') == 'function_call']
        return final if done_tools == [i for i in final.get('output', []) if i.get('type') == 'function_call'] else {}
    if frames[-1].get('type') != 'message_stop':
        return {}
    end = [f.get('delta', {}).get('stop_reason') for f in frames if f.get('type') == 'message_delta']
    calls = {}
    closed = set()
    for frame in frames:
        i = frame.get('index')
        kind = frame.get('type')
        block = frame.get('content_block', {})
        if kind == 'content_block_start' and block.get('type') == 'tool_use':
            if type(i) is not int or i in calls:
                return {}
            calls[i] = [{**block}, '']
        elif i in calls and kind == 'content_block_delta' and frame.get('delta', {}).get('type') == 'input_json_delta':
            if i in closed:
                return {}
            calls[i][1] += frame['delta']['partial_json']
        elif i in calls and kind == 'content_block_stop':
            closed.add(i)
    if end != ['tool_use'] or closed != set(calls):
        return {}
    return {'stop_reason': 'tool_use', 'content': [{**calls[i][0], 'input': json.loads(calls[i][1])} for i in sorted(calls)]}
