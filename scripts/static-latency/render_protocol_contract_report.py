#!/usr/bin/env python3
"""离线汇总本轮三协议兼容性证据；不把缺证据或历史结果计作通过。"""
import argparse
from collections import Counter, defaultdict
from html import escape
import json
from pathlib import Path

from compare_feature_contract_evidence import compare as compare_feature
from compare_tool_contract_evidence import compare as compare_body
from slbench.header_fixture_probe import CASE_COUNT
from slbench.tool_fixture_provision import SPECS
from run_tool_contract_replay import CHOICE_MODES


NEGATIVE_PARAMETERS = {'tool_choice_auto', 'tool_choice_none', 'tool_choice_required', 'tool_choice_any', 'result_is_error_true'}
EXPECTED_SIZES = {'headers': CASE_COUNT, 'json-tools': 16, 'parameters': 93, 'sse': 42, 'features': 43, 'cache': 18}
LABELS = {'pass': '通过', 'fail': '异常', 'unverified': '未验证', 'blocked': '阻塞', 'excluded': '排除', 'observed': '仅观测'}


def read(path, lines=False):
    if not path.is_file() or not path.stat().st_size:
        return [] if lines else {}
    with path.open(encoding='utf-8') as stream:
        return [json.loads(line) for line in stream if line.strip()] if lines else json.load(stream)


def evidence(path, prefix):
    result = defaultdict(list)
    if path.is_file():
        with path.open(encoding='utf-8') as stream:
            for line in stream:
                _, found, raw = line.partition(prefix + '_FIXTURE_EVIDENCE ')
                if found:
                    try:
                        event = json.loads(raw)
                        result[event['nonce']].append(event)
                    except (ValueError, KeyError):
                        continue
    return result


def issue(path, expected, actual):
    return {'path': path, 'expected': expected, 'actual': actual}


def conclusion(failures, unverified=()):
    return 'fail' if failures else 'unverified' if unverified else 'pass'


def rid(headers):
    return next((headers[key] for key in ('x-request-id', 'request-id', 'requestid') if key in headers), None)


def entry(suite, name, source, status, checks=None, observations=None):
    return {'suite': suite, 'case': name, 'protocol': source.get('protocol'), 'version': source.get('version'),
            'entry': source.get('entry', 'gateway'), 'http': source.get('http'), 'nonce': source.get('nonce'),
            'requestId': source.get('requestId') or rid(source.get('headers', {})), 'status': status,
            'checks': checks or [], 'observations': observations or []}


def summarize_headers(report):
    for case in report.get('cases', []):
        statuses = Counter(a['status'] for a in case['assertions'])
        state = next((s for s in ('fail', 'blocked', 'unverified') if statuses[s]), 'pass')
        details = [a for a in case['assertions'] if a['status'] not in ('pass', 'observed')]
        observations = [a for a in case['assertions'] if a['status'] == 'observed']
        gw = case['gateway']
        observations.append(issue('gateway/evidence', 'response snapshot', {'headers': gw.get('headers', {}), 'error': gw.get('error')}))
        observations.append(issue('direct/evidence', 'Mock reference', {'nonce': case['direct']['nonce'], 'http': case['direct'].get('http')}))
        yield entry('headers', case['scenario'], {**case, **gw}, state, details, observations)


def body_evidence(row, events):
    diffs, unverified = [], []
    slug = row['protocol']
    stage = 'call' if row['phase'] == 'call' else 'result'
    matched = [e for e in events if e.get('mockerCode') == SPECS[slug].code and e.get('stage') == stage]
    if len(matched) != 1:
        return diffs, [issue('mock/capture', 'one matching record', len(matched))]
    event = matched[0]
    upstream = event['body'].copy()
    # 仅比较现有取证可见字段；不把 allowlist 隐去的值认作透传丢失。
    for diff in compare_body(row['sent'], upstream):
        path = diff['path']
        value = diff.get('received')
        if path == '/store' or path.endswith('/_unrecordedKeyCount'):
            continue
        if path == '/model' and value == SPECS[slug].model:
            continue
        if value == '[redacted]' or (path.startswith('/tool_choice') and isinstance(value, dict) and '[redacted]' in str(value)):
            unverified.append(issue(path, 'observer-redacted value', '[redacted]'))
        else:
            diffs.append(issue(path, diff.get('sent', '[absent]'), diff.get('received', '[absent]')))
    return diffs, unverified


def parameter_path(slug, phase):
    return {'chat': ('messages[2].tool_call_id', 'messages[2].content'),
            'responses': ('input[2].call_id', 'input[2].output'),
            'messages': ('messages[2].content[0].tool_use_id', 'messages[2].content[0].content')}[slug][phase == 'wrongResult']


def replay_rows(rows, lookup):
    for row in rows:
        suite, phase, name = row['suite'], row['phase'], row['scenario']
        case = f'{name}/{phase}'
        if row.get('status') in ('excluded', 'blocked', 'unverified'):
            yield entry(suite, case, row, row['status'], [issue('execution', 'completed', row.get('reason') or row.get('transportError') or 'out of scope')])
            continue
        diffs, obs = body_evidence(row, lookup.get(row['nonce'], []))
        expected = (400 if name in NEGATIVE_PARAMETERS else 200) if suite == 'parameters' else (200 if phase in ('call', 'result') else 400)
        if expected != row['http']:
            diffs.append(issue('response/http', expected, row['http']))
        if suite == 'sse' and expected == 200:
            for check, ok in (row.get('checks') or {'toolFrames': False}).items():
                if not ok:
                    diffs.append(issue('response/sse/' + check, True, ok))
            if row.get('protocol') != 'chat' and row.get('eventTypes', [])[-1:] == ['[DONE]']:
                obs.append(issue('response/sse/transportSuffix', 'protocol terminal event', 'trailing [DONE]'))
        if suite == 'sse' and expected == 400:
            err = row.get('error', {})
            if name == 'parameter' and (row['protocol'] != 'messages' or row['entry'] == 'direct'):
                expected_path = parameter_path(row['protocol'], phase)
                if err.get('param') != expected_path:
                    diffs.append(issue('response/error/param', expected_path, err.get('param')))
            obs.append(issue('response/error', 'error profile: ' + name, err))
        yield entry(suite, case, row, conclusion(diffs, [a for a in obs if a['path'].startswith(('/','mock/'))]), diffs, obs)


def json_tool_rows(report, lookup):
    for run in report.get('runs', []):
        for case in run['cases']:
            row = {**case, 'phase': case['case'], 'protocol': run['protocol'],
                   'version': run.get('anthropicVersion'), 'nonce': run['nonce']}
            stage = 'call' if row['phase'] == 'call' else 'result'
            outcome = 'invalid_tool_result' if row['phase'].startswith('wrong') else 'accepted'
            # 同一 nonce 的两个负例共享阶段，从已验证顺序中取对应原始请求。
            events = lookup.get(run['nonce'], [])
            ordered = events[run['cases'].index(case):run['cases'].index(case) + 1] if len(events) == len(run['cases']) else []
            actual = ordered if not ordered or ordered[0].get('stage') == stage and ordered[0].get('outcome') == outcome else []
            diffs, obs = body_evidence(row, actual)
            if not case['pass']:
                diffs.append(issue('response/http+error', '200 success' if outcome == 'accepted' else '400 invalid_tool_result',
                                   {'http': case['http'], 'code': case.get('errorCode'), 'param': case.get('errorParam')}))
            yield entry('json-tools', case['case'], row, conclusion(diffs, obs), diffs, obs)


def feature_rows(suite, report, lookup):
    for case in report.get('cases', []):
        matched = compare_feature(case, lookup.get(case['nonce'], []))
        diff = [issue(x['field'], x['expected'], x['actual']) for x in matched['mismatches']]
        if not matched['passed']:
            diff.append(issue('response/http+error', 'fixture behavior matches positive/negative expectation',
                              {'http': case.get('http'), 'code': case.get('errorCode'), 'param': case.get('errorParam')}))
        if 'cachePolicyVerdict' in matched:
            diff.append(issue('cachePolicyVerdict', case['cachePolicyCase'], matched['cachePolicyVerdict']))
        verdict_rows = [d for d in diff if d['path'] != 'cachePolicyVerdict']
        state = 'unverified' if matched['captureCount'] != 1 else conclusion(verdict_rows)
        yield entry(suite, case['scenario'] + '/' + case['case'], case, state, diff if state != 'pass' else [],
                    [x for x in diff if x['path'] == 'cachePolicyVerdict'] if state == 'pass' else [])


def replace_choice_cases(records, directory):
    """只替换上一版的 24 条未验证样本；其他套件继续使用原请求证据。"""
    def key(row):
        return tuple(row[field] for field in ('protocol', 'version', 'entry', 'case'))

    original = {key(row): row for row in records if row['suite'] == 'parameters'
                and row['status'] == 'unverified' and row['case'].split('/')[0] in CHOICE_MODES}
    raw = read(directory / 'replay.jsonl', lines=True)
    lookup = evidence(directory / 'mock-evidence.log', 'TOOL')
    retested = list(replay_rows(raw, lookup))
    fresh = {key(row): row for row in retested}
    if len(original) != 24 or len(retested) != 24 or fresh.keys() != original.keys():
        raise ValueError('Tool-choice retest must match all 24 original unverified cases, without duplicates.')

    def observed_choice(body):
        choice = body.get('tool_choice')
        return choice.get('type') if isinstance(choice, dict) else choice

    for row, source in zip(retested, raw):
        previous = original[key(row)]
        row['observations'].append(issue('retest/previous-request', 'original unverified sample',
                                         {'requestId': previous['requestId'], 'nonce': previous['nonce']}))
        received = [e for e in lookup.get(row['nonce'], []) if e.get('mockerCode') == SPECS[row['protocol']].code
                    and e.get('stage') == 'call']
        if len(received) == 1:
            row['observations'].append(issue(
                '/tool_choice/type' if row['protocol'] == 'messages' else '/tool_choice',
                observed_choice(source.get('sent', {})), observed_choice(received[0]['body'])))
    return [fresh[key(row)] if row['suite'] == 'parameters' and key(row) in fresh else row for row in records]


def write_html(path, rows, choice_retest=False, headers_only=False, expanded=False):
    def enc(data):
        return escape(data if isinstance(data, str) else json.dumps(data, ensure_ascii=False))

    def details(row):
        groups = []
        for label, checks in (('异常或阻塞', row['checks']), ('观测', row['observations'])):
            if checks:
                groups.append(f'<details><summary>{label}（{len(checks)}）</summary><pre>{enc(checks)}</pre></details>')
        return ''.join(groups)

    with path.open('x', encoding='utf-8') as out:
        out.write('''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>AGIOne 三协议兼容性回归</title><style>body{font:15px system-ui;margin:2rem;color:#192638;background:#f6f8fb}table{border-collapse:collapse;width:100%;background:white}td,th{padding:.5rem;border:1px solid #dbe3ed;text-align:left;overflow-wrap:anywhere}code,pre{white-space:pre-wrap;overflow-wrap:anywhere}.fail,.blocked{color:#a41425}.pass{color:#176546}summary{cursor:pointer}.scroll{overflow-x:auto}</style>''')
        if expanded:
            out.write('<h1>AGIOne 场景 3 · P0–P2 增量回归</h1><p>配置回读、网关发包、Mock 取证与对客结果独立判定。'
                      '发布不自动审核；合成工具和媒体不代表真实模型执行能力。'
                      '范围以表格为准；不重测 prompt_cache_key、store 或 T079。</p>')
        elif headers_only:
            out.write('<h1>AGIOne 三协议 Header 专项回归</h1><p>用独立用例验证错误映射、公开参数及网关生成的重试提示；不修改网关策略。</p>')
        else:
            out.write('<h1>AGIOne 三协议兼容性回归</h1><p>本轮不改变 AGIOne 参数策略，不重测真实模型、T079 或 store。Mock 缓存不代表供应商命中。</p>'
                      '<p>SSE 中非 Chat 尾随 [DONE] 单列观测。</p>')
        out.write('<p>隔离 Mock：Chat Completions、Responses、Messages（两个版本）。下表按用例计数；仅观测不等于通过。</p>')
        if choice_retest:
            out.write('<p>增量复测：仅替换 tool_choice 的 24 条未验证记录，展示本次请求和上一版请求关联；Header 与其他套件沿用原始证据，未重新测试或修复。</p>')
        out.write('<ul>')
        for suite in dict.fromkeys(row['suite'] for row in rows):
            counts = Counter(row['status'] for row in rows if row['suite'] == suite)
            out.write(f'<li>{enc(suite)}：{enc("，".join(f"{LABELS[s]} {n}" for s, n in counts.items()))}</li>')
        out.write('</ul><div class="scroll"><table><thead><tr><th>套件 / 用例</th><th>协议 / 入口</th><th>结论 / HTTP</th><th>请求关联</th><th>证据</th></tr></thead><tbody>')
        for row in rows:
            state = row['status']
            out.write(f'<tr><td>{enc(row["suite"])} / {enc(row["case"])}</td><td>{enc(row["protocol"] or "—")} {enc(row["version"] or "")} / {enc(row["entry"])}</td>'
                      f'<td class="{state}">{LABELS[state]} / {enc(row["http"] or "—")}</td>'
                      f'<td><code>request-id: {enc(row["requestId"] or "—")}<br>nonce: {enc(row["nonce"] or "—")}</code></td><td>{details(row)}</td></tr>')
        out.write('</tbody></table></div></html>\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--html', type=Path, required=True)
    parser.add_argument('--json', type=Path, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--parameter-retest', type=Path, help='包含 replay.jsonl 和 mock-evidence.log 的 24 条 tool_choice 复测目录。')
    mode.add_argument('--headers-only', action='store_true')
    args = parser.parse_args()
    root = args.directory
    records = list(summarize_headers(read(root / 'headers-final-checked.json')))
    sizes = {'headers': CASE_COUNT} if args.headers_only else EXPECTED_SIZES
    if not args.headers_only:
        tool = evidence(root / 'mock-evidence.log', 'TOOL')
        records.extend(json_tool_rows(read(root / 'json-tools.json'), tool))
        records.extend(replay_rows((r for r in read(root / 'replay.jsonl', lines=True) if r['suite'] == 'parameters'), tool))
        records.extend(replay_rows(read(root / 'sse-final.jsonl', lines=True), evidence(root / 'final-mock-evidence.log', 'TOOL')))
        feature = evidence(root / 'mock-evidence.log', 'FEATURE')
        for suite in ('features', 'cache'):
            records.extend(feature_rows(suite, read(root / f'{suite}.json'), feature))
        if args.parameter_retest:
            records = replace_choice_cases(records, args.parameter_retest)
            # 增量 tool_choice 模式继续接受原版五类 Header 的历史快照，不误判为本轮覆盖不足。
            sizes = {**sizes, 'headers': 20} if {r['case'] for r in records if r['suite'] == 'headers'} == {
                'json', 'sse', 'reject', 'limited', 'fault'} else sizes
        for name in ('T079', 'store', '真实模型专项'):
            records.append(entry('scope', name, {}, 'excluded'))
    for suite, expected in sizes.items():
        actual = sum(r['suite'] == suite for r in records)
        if actual != expected:
            records.append(entry(suite, 'coverage', {}, 'blocked', [issue('caseCount', expected, actual)]))
    with args.json.open('x', encoding='utf-8') as out:
        json.dump(records, out, ensure_ascii=False, indent=2)
        out.write('\n')
    write_html(args.html, records, choice_retest=bool(args.parameter_retest), headers_only=args.headers_only)
    return int(any(r['status'] in ('fail', 'unverified', 'blocked') for r in records))


if __name__ == '__main__':
    raise SystemExit(main())
