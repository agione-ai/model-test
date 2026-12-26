"""解析合成思考和终态事件；不在证据里写入不透明字段。"""
import json

from .tool_sse_contract import events


def analyze_wire(slug, scenario, nonce, raw, stream):
    frames = list(events(raw)) if stream else []
    payload = {} if stream else json.loads(raw)
    if stream and (not frames or any(f.get('type') == '[invalid-json]' for f in frames)):
        return False, {}
    if stream and slug != 'chat' and frames[-1].get('type') == '[DONE]':
        frames.pop()
    if stream and not frames:
        return False, {}
    if scenario == 'expand-reason-wire':
        return _reasoning(slug, nonce, frames, payload, stream)
    return _terminal(slug, scenario.endswith('-cut'), frames, payload, stream), {}


def _reasoning(slug, nonce, frames, payload, stream):
    opaque, call = 'fixture-opaque-' + nonce, 'call_fixture_' + nonce
    if slug == 'chat':
        usage = next((x.get('usage') or {} for x in frames if x.get('usage')), {}) if stream else payload.get('usage', {})
        return (not stream or frames[-1].get('type') == '[DONE]') and usage.get('completion_tokens_details', {}).get('reasoning_tokens') == 3, {}
    if slug == 'responses':
        if stream:
            if frames[-1].get('type') != 'response.completed':
                return False, {}
            summary = ''.join(x.get('delta', '') for x in frames if x.get('type') == 'response.reasoning_summary_text.delta')
            if summary != 'synthetic-summary':
                return False, {}
            payload = frames[-1].get('response', {})
        output = payload.get('output') or []
        reasoning = next((x for x in output if x.get('type') == 'reasoning'), {})
        tool = next((x for x in output if x.get('type') == 'function_call'), {})
        ok = (payload.get('status') == 'completed' and reasoning.get('encrypted_content') == opaque
              and reasoning.get('summary') == [{'type': 'summary_text', 'text': 'synthetic-summary'}]
              and tool.get('call_id') == call and tool.get('name') == 'scene3_reason'
              and json.loads(tool['arguments']) == {'key': 'safe'})
        return ok, {'reasoning': reasoning, 'tool': tool} if ok else {}
    if stream:
        if frames[-1].get('type') != 'message_stop':
            return False, {}
        stop = next((x.get('delta', {}).get('stop_reason') for x in frames if x.get('type') == 'message_delta'), None)
        starts = {x.get('index'): x.get('content_block', {}) for x in frames if x.get('type') == 'content_block_start'}
        by_type = {x.get('type'): (i, x) for i, x in starts.items()}
        if not {'thinking', 'tool_use'} <= by_type.keys():
            return False, {}
        t_index, t = by_type['thinking']
        c_index, c = by_type['tool_use']
        closed = {x.get('index') for x in frames if x.get('type') == 'content_block_stop'}
        if not {t_index, c_index} <= closed:
            return False, {}
        def collect(index, kind, field):
            return ''.join(x['delta'].get(field, '') for x in frames if x.get('type') == 'content_block_delta'
                           and x.get('index') == index and x.get('delta', {}).get('type') == kind)
        payload = {'stop_reason': stop, 'content': [
            {**t, 'thinking': collect(t_index, 'thinking_delta', 'thinking'), 'signature': collect(t_index, 'signature_delta', 'signature')},
            {**c, 'input': json.loads(collect(c_index, 'input_json_delta', 'partial_json'))}]}
    thinking = next((x for x in payload.get('content', []) if x.get('type') == 'thinking'), {})
    tool = next((x for x in payload.get('content', []) if x.get('type') == 'tool_use'), {})
    ok = (payload.get('stop_reason') == 'tool_use' and thinking.get('signature') == opaque and thinking.get('thinking') == 'synthetic-summary'
          and tool.get('id') == call and tool.get('name') == 'scene3_reason' and tool.get('input') == {'key': 'safe'})
    return ok, {'reasoning': thinking, 'tool': tool} if ok else {}


def _terminal(slug, cut, frames, payload, stream):
    if slug == 'chat':
        if stream and frames[-1].get('type') != '[DONE]':
            return False
        choices = [c for f in frames for c in f.get('choices', [])] if stream else payload.get('choices', [])
        key = 'delta' if stream else 'message'
        field = 'content' if cut else 'refusal'
        text = ''.join(c.get(key, {}).get(field) or '' for c in choices)
        reason = [c.get('finish_reason') for c in choices if c.get('finish_reason')]
        return reason == ['length' if cut else 'stop'] and text == ('{"result":{' if cut else 'synthetic-refusal')
    if slug == 'responses':
        if stream:
            expected = 'response.incomplete' if cut else 'response.completed'
            if frames[-1].get('type') != expected:
                return False
            payload = frames[-1].get('response', {})
        if cut:
            return payload.get('status') == 'incomplete' and (payload.get('incomplete_details') or {}).get('reason') == 'max_output_tokens'
        return any(part.get('type') == 'refusal' for item in payload.get('output', []) for part in item.get('content', []))
    if stream and frames[-1].get('type') != 'message_stop':
        return False
    reason = next((x.get('delta', {}).get('stop_reason') for x in frames if x.get('type') == 'message_delta'), None) if stream else payload.get('stop_reason')
    return reason == ('max_tokens' if cut else 'refusal')
