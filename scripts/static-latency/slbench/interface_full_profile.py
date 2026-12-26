"""完整接口档：对旧矩阵做确定性投影，保留来源，剔除范围外的旧用例。"""
import hashlib
import json
from uuid import uuid4

from run_tool_contract_replay import BASELINES, materialize, run_case
from .closure_cases import versions
from .header_fixture_probe import SCENARIOS
from .tool_fixture_probe import build_case, continuation
from .tool_fixture_provision import SPECS

NEGATIVE_PARAMETERS = {'tool_choice_auto', 'tool_choice_none', 'tool_choice_required', 'tool_choice_any', 'result_is_error_true'}
SYNTHETIC_NONCE = 'a' * 32


def canonical_payload(row):
    """仅移除已约定的模型别名、nonce 和暂不测的 store；保留缺省与显式 null。"""
    cleaned = {k: v for k, v in row['sent'].items() if k not in ('model', 'store')}
    return json.dumps(cleaned, ensure_ascii=False, sort_keys=True, separators=(',', ':')).replace(row['nonce'], SYNTHETIC_NONCE)


def key_of(row):
    payload = canonical_payload(row)
    return (row['protocol'], row['version'], row['phase'], payload)


def legacy_json_rows():
    for slug in SPECS:
        for version in versions(slug):
            body = build_case(slug, SPECS[slug].model, SYNTHETIC_NONCE)
            for case in ('call', 'result', 'wrongId', 'wrongResult'):
                sent = body if case == 'call' else continuation(slug, body, 'call_fixture_' + SYNTHETIC_NONCE, SYNTHETIC_NONCE, case)
                yield {'suite': 'json-tools', 'protocol': slug, 'version': version, 'phase': case, 'scenario': 'legacy',
                       'entry': 'gateway', 'sent': sent, 'nonce': SYNTHETIC_NONCE}


def frozen_matrix():
    """相同协议、版本、轮次和规范请求只执行一次；正负预期冲突时停止。"""
    history = [*materialize(BASELINES / 'parameters.jsonl', BASELINES / 'sse.json'), *legacy_json_rows()]
    grouped = {}
    mapping = []
    counters = {}
    for row in history:
        source = row['suite']
        counters[source] = counters.get(source, 0) + 1
        reference = {'source': f'{source}:{counters[source]:03d}', 'suite': source, 'protocol': row['protocol'],
                     'version': row['version'], 'case': f"{row['scenario']}/{row['phase']}", 'entry': row['entry']}
        if row.get('excluded'):
            mapping.append({**reference, 'disposition': 'excluded', 'reason': 'store_held_out'})
            continue
        key = key_of(row)
        negative = row['phase'].startswith('wrong') or row['scenario'] in NEGATIVE_PARAMETERS
        normalized = json.loads(key[-1])
        stable_id = 'legacy-' + hashlib.sha256(json.dumps(key, ensure_ascii=False).encode()).hexdigest()[:16]
        if key not in grouped:
            grouped[key] = {**row, 'id': stable_id, 'sent': normalized, 'nonce': SYNTHETIC_NONCE,
                            'negative': negative, 'references': [], 'historicalScenarios': []}
        work = grouped[key]
        if work['negative'] != negative:
            raise ValueError('Conflicting expectations for identical historical payload.')
        work['references'].append(reference['source'])
        work['historicalScenarios'].append((source, row['scenario']))
        mapping.append({**reference, 'disposition': 'merged' if len(work['references']) > 1 else 'retained',
                        'targetCaseId': stable_id})
    for job in grouped.values():
        # 流式轮次统一归至 SSE，即使输入来源同时出现在参数矩阵中。
        job['suite'] = 'sse' if job['sent'].get('stream') is True else ('json-tools' if any(a == 'json-tools' for a, _ in job['historicalScenarios'])
                                                                    else 'parameters')
    return sorted(grouped.values(), key=lambda j: j['phase'] != 'call'), mapping


def descriptive_mapping():
    """旧特性与缓存矩阵的覆盖归属；不把资源管理和缓存暗中加回接口主线。"""
    for slug in SPECS:
        for version in versions(slug):
            profile = {'protocol': slug, 'version': version}
            for scenario in SCENARIOS:
                yield {**profile, 'suite': 'headers', 'source': 'headers:' + scenario, 'disposition': 'retained',
                       'targetCase': scenario}
            for feature, target in (('schema/valid', 'legacy_schema_json'), ('schema/invalid_shape', 'legacy_schema_json_invalid'),
                                    ('image/png', 'inline_png'), ('image/wrong_mime', 'inline_png_wrong_mime')):
                yield {**profile, 'suite': 'features', 'source': feature, 'disposition': 'merged' if feature == 'image/png' else 'retained',
                       'targetCase': target}
            for case in ('cold', 'repeat', 'changed_prefix'):
                yield {**profile, 'suite': 'features', 'source': 'cache/' + case, 'disposition': 'excluded', 'reason': 'cache_held_out'}
            if slug == 'responses':
                for ref in ('conversation', 'previous_response_id'):
                    for mode in ('state-write/', 'state-read/', 'state-read/unknown_'):
                        yield {**profile, 'suite': 'features', 'source': mode + ref, 'disposition': 'excluded',
                               'reason': 'stored_state_outside_interface_scope'}
            else:
                for feature, case in (('state-write/client_history', 'history_initial'), ('state-read/client_history', 'history_replay'),
                                      ('state-read/missing_client_history', 'history_missing')):
                    yield {**profile, 'suite': 'features', 'source': feature, 'disposition': 'retained', 'targetCase': case}
    for slug in ('chat', 'responses'):
        for arm in ('default', 'configured'):
            for scenario in ('cold', 'repeat', 'changed_prefix', 'changed_key'):
                yield {'suite': 'cache', 'protocol': slug, 'source': f'{arm}/{scenario}', 'disposition': 'excluded', 'reason': 'cache_held_out'}
        yield {'suite': 'cache', 'protocol': slug, 'source': 'configured/simulated_rejection', 'disposition': 'excluded', 'reason': 'cache_held_out'}
    for item in ('T079', 'store', 'real-model-capability'):
        yield {'suite': 'scope', 'source': item, 'disposition': 'excluded', 'reason': 'outside_interface_scope'}


def run_legacy(client, origin, key, targets, jobs):
    calls = {}
    for job in jobs:
        # 记录当前一次可对账的真实合成调用；两个回填变体不能共享证据行。
        slug, version = job['protocol'], job['version']
        family = 'sse' if any(source == 'sse' for source, _ in job['historicalScenarios']) else 'parameters'
        flow = (slug, version, family)
        for side in ('direct', 'gateway'):
            wire_case = {**job, 'entry': side, 'excluded': False}
            want_chain = job['suite'] == 'sse' and job['phase'] == 'result'
            nonce = calls.pop((side, *flow), None) if want_chain else None
            # 旧矩阵有独立形态探针；没有首轮时不冒充已完成两轮交互。
            if want_chain and nonce is None:
                wire_case['suite'] = 'parameters'
            outcome = run_case(client, targets, origin, key, wire_case, nonce, verify_success=True)
            if job['suite'] == 'sse' and job['phase'] == 'call' and outcome.get('http') == 200 \
                    and all(outcome.get('checks', {}).values()) and outcome.get('checks', {}).get('payload'):
                calls[(side, *flow)] = outcome['nonce']
            yield {**outcome, 'suite': job['suite'], 'case': job['id'], 'legacy': True,
                   'negative': job['negative'], 'legacyReferences': job['references'],
                   'historicalScenarios': job['historicalScenarios'], 'correlatedPriorCall': nonce is not None}
