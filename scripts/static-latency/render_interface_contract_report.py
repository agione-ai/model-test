#!/usr/bin/env python3
"""配对归档同协议接口证据：隔离对照、网关差异与不适用分别记账。"""
import argparse
from collections import Counter, defaultdict
from html import escape
import json
from pathlib import Path

from render_expanded_contract_report import analyze
from render_protocol_contract_report import body_evidence, entry as report_entry, evidence, issue, parameter_path, read, rid
from slbench.header_fixture_probe import evaluate, parse_evidence
from slbench.interface_acceptance import POLICY, observe_request_shapes
from slbench.interface_profile import CAPABILITIES

LABELS = {'pass': '通过', 'observed': '已观测（不阻断）', 'fail': '接口差异', 'unverified': '未验证'}
SUITES = {'headers': '双向 Header', 'body': '请求体与标准响应', 'terminal': 'Responses 截断终态',
          'tools': '工具调用与回填', 'structured': '结构化输出', 'png': '内联 PNG',
          'reasoning-parameters': '思考参数', 'reasoning-wire': '思考响应及回填', 'reasoning-preflight': '思考路由回读',
          'history': '客户端历史回放', 'json-tools': '历史 JSON 工具', 'sse': '历史 SSE', 'parameters': '历史参数边界'}
GROUPS = ('headers', 'json-tools', 'parameters', 'sse', 'features')
EXCLUDED = ('发布、草稿和审核流程', '默认值后台配置流程、平台额度策略', '缓存专项与 store、T079',
            '后台任务、会话资源管理、托管工具', '真实 Beta 权限与真实能力认证', '聚合和跨协议转换',
            '文件、音频、供应商媒体识别', '非代表性参数组合和并发压测')


def header_pairs(cases, lines):
    nonces = {r[side]['nonce'] for r in cases for side in ('direct', 'gateway')}
    received = parse_evidence(lines, nonces)
    for case in cases:
        checked = evaluate(case, received, text_rejection_is_bad_request=True)
        by_side = {}
        for side in ('direct', 'gateway'):
            row = case[side]
            assertions = [a for a in checked['assertions'] if a['path'].startswith(side + '/')]
            flags = {a['status'] for a in assertions}
            result = 'unverified' if flags & {'blocked', 'unverified'} else 'fail' if 'fail' in flags else 'pass'
            by_side[side] = {'status': result, 'http': row.get('http'), 'nonce': row['nonce'],
                             'requestId': next((row['headers'][k] for k in ('request-id', 'x-request-id', 'requestid') if k in row['headers']), None),
                             'headers': row['headers'], 'error': row.get('error'),
                             'checks': [a for a in assertions if a['status'] not in ('pass', 'observed')],
                             'observations': [a for a in assertions if a['status'] == 'observed']}
        yield aggregate('headers', case['protocol'], case.get('version'), case['scenario'], by_side)


def legacy_result(raw, logs):
    name, suite = raw['case'], raw['suite']
    raw = {**raw, 'requestId': rid(raw.get('headers', {}))}
    if raw.get('status') in ('blocked', 'unverified'):
        return report_entry(suite, name, raw, 'unverified', [issue('execution', 'completed', raw.get('reason') or raw.get('transportError'))])
    checks, notes = body_evidence(raw, logs.get(raw['nonce'], []))
    uncovered = bool(notes)
    expected_http = 400 if raw['negative'] else 200
    if raw.get('http') != expected_http:
        checks.append(issue('response/http', expected_http, raw.get('http')))
    expected_type = 'text/event-stream' if not raw['negative'] and raw['sent'].get('stream') else 'application/json'
    if raw.get('headers', {}).get('content-type') != expected_type:
        checks.append(issue('response/content-type', expected_type, raw['headers'].get('content-type')))
    if raw['negative']:
        err = raw.get('error', {})
        notes.append(issue('response/error', 'verified profile', err))
        profile = raw.get('scenario')
        if profile == 'parameter' and (raw['protocol'] != 'messages' or raw['entry'] == 'direct'):
            path = parameter_path(raw['protocol'], raw['phase'])
            if err.get('param') != path:
                checks.append(issue('response/error/param', path, err.get('param')))
        if raw['entry'] == 'direct' and raw['phase'] in ('wrongId', 'wrongResult') and profile == 'legacy' and err.get('code') != 'invalid_tool_result':
            checks.append(issue('response/error/code', 'invalid_tool_result', err.get('code')))
    elif raw.get('http') == 200:
        for key, ok in (raw.get('checks') or {'toolPayload': False}).items():
            if not ok:
                checks.append(issue('response/' + key, True, ok))
    if raw['phase'] == 'result' and raw.get('sent', {}).get('stream'):
        notes.append(issue('request/roundTrip', 'live call ID when matched; otherwise historical synthetic replay', raw['correlatedPriorCall']))
    # 缺少取证或脱敏时只记录现象，不认定成网关字段丢失。
    state = 'unverified' if uncovered else 'fail' if checks else 'pass'
    return report_entry(suite, name, raw, state, checks, notes)


def body_pairs(cases, logs, tool_logs=None):
    pairs = defaultdict(dict)
    for raw in cases:
        suite = raw['suite']
        base = (suite, raw.get('protocol'), raw.get('version'), raw['case'])
        entry = raw.get('entry', 'gateway')
        item = legacy_result(raw, tool_logs or {}) if raw.get('legacy') else analyze(raw, logs)
        item['contentType'] = raw.get('contentType')
        if 'wireTerminals' in raw:
            item['wireTerminals'] = raw['wireTerminals']
            item['wireErrorCodes'] = raw.get('wireErrorCodes', [])
        if 'doneSentinel' in raw:
            item['observations'].append({'path': 'response/sse/[DONE]', 'actual': raw['doneSentinel']})
        if raw.get('clientCheck') and raw.get('contentType') != raw.get('expectedContentType'):
            if item['status'] not in ('unverified', 'blocked'):
                item['status'] = 'fail'
            item['checks'].append({'path': 'response/content-type', 'expected': raw.get('expectedContentType'), 'actual': raw.get('contentType')})
        if raw.get('errorCode') is not None:
            item['errorCode'] = raw['errorCode']
        observe_request_shapes(raw, item)
        if entry in pairs[base]:
            raise ValueError(f'Duplicate baseline or gateway result: {base!r}')
        if raw.get('legacy'):
            item['legacyReferences'] = raw['legacyReferences']
            item['historicalScenarios'] = raw['historicalScenarios']
        pairs[base][entry] = item
    for (suite, slug, version, name), sides in pairs.items():
        yield aggregate(suite, slug, version, name, sides)


def aggregate(suite, slug, version, name, sides):
    d, g = sides.get('direct'), sides.get('gateway')
    if not d or not g or d['status'] != 'pass' or g['status'] not in ('pass', 'fail', 'observed'):
        verdict = 'unverified'
    else:
        verdict = g['status']
    group = suite
    if suite in ('body', 'reasoning-parameters'):
        group = 'parameters'
    elif suite == 'tools':
        group = 'json-tools' if 'json_' in name else 'sse'
    elif suite == 'terminal':
        group = 'sse'
    elif suite not in GROUPS:
        group = 'features'
    return {'suite': suite, 'group': group, 'protocol': slug, 'version': version, 'case': name, 'status': verdict,
            'direct': d, 'gateway': g, 'legacyReferences': (g or d or {}).get('legacyReferences', [])}


def missing_mappings(coverage, rows):
    ids = {r['case'] for r in rows}
    named = {(r['protocol'], r['version'], r['case']) for r in rows}
    return [r for r in coverage if r['disposition'] != 'excluded'
            and (r['targetCaseId'] not in ids if 'targetCaseId' in r else (r['protocol'], r['version'], r['targetCase']) not in named)]


def write_summary(out, grouped):
    """统一显示分类及合计，明细区不再重复统计。"""
    total = Counter()

    def cells(count):
        return ''.join(f'<td class="{status if count[status] else "zero"}">{count[status]}</td>' for status in LABELS)

    out.write('<section aria-labelledby="test-summary"><h2 id="test-summary">测试汇总</h2>'
              '<div class="scroll"><table class="test-summary" aria-labelledby="test-summary">'
              '<thead><tr><th scope="col">分类</th>'
              + ''.join(f'<th scope="col">{escape(label)}</th>' for label in LABELS.values())
              + '</tr></thead><tbody>')
    for family, cases in grouped.items():
        count = Counter(r['status'] for r in cases)
        total.update(count)
        out.write(f'<tr><th scope="row"><a href="#{family}">{family}</a></th>{cells(count)}</tr>')
    out.write(f'</tbody><tfoot><tr><th scope="row">合计（{sum(total.values())}）</th>{cells(total)}'
              '</tr></tfoot></table></div></section>')


def write_report(path, report):
    def enc(value):
        return escape(value if isinstance(value, str) else json.dumps(value, ensure_ascii=False))

    def request(row):
        if not row:
            return '未执行'
        ids = ' · '.join(str(row[k]) for k in ('requestId', 'nonce') if row.get(k))
        return f'HTTP {enc(str(row.get("http") or "—"))}<br><code>{enc(ids or "—")}</code>'

    def detail(row):
        if row is None:
            return '缺少记录'
        keys = ('checks', 'observations', 'headers', 'error', 'errorCode', 'wireTerminals', 'wireErrorCodes',
                'legacyReferences', 'historicalScenarios')
        return '<pre>' + enc({k: row[k] for k in keys if row.get(k)}) + '</pre>'

    with path.open('x', encoding='utf-8') as out:
        out.write('''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>场景 3 · 接口兼容性对照</title><style>
body{font:15px system-ui;color:#192638;background:#f7f9fc;margin:2rem}
table{border-collapse:collapse;background:white;width:100%}th,td{padding:.55rem;border:1px solid #dce4ee;vertical-align:top;text-align:left}
code,pre{white-space:pre-wrap;overflow-wrap:anywhere}.scroll{overflow:auto}
.fail{color:#a42432}.pass{color:#156339}.unverified,.observed{color:#84500f}.zero{color:#536478}summary{cursor:pointer}
.test-summary{min-width:28rem}.test-summary td,.test-summary thead th:not(:first-child){text-align:right;font-variant-numeric:tabular-nums}
.test-summary thead,.test-summary tfoot{background:#edf2f8}.test-summary tfoot{font-weight:700}
.case-details{min-width:38rem}.case-details thead th{white-space:nowrap}.case-details td:last-child{min-width:7em}
.report-notes{margin-top:2rem}@media(max-width:600px){body{margin:1rem}}
</style></head><body><h1>场景 3 · AGIOne 接口兼容性对照</h1>''')
        grouped = defaultdict(list)
        for row in report['cases']:
            grouped[row['group']].append(row)
        grouped = {family: grouped[family] for family in GROUPS if grouped[family]}
        write_summary(out, grouped)
        for family, cases in grouped.items():
            out.write(f'<h2 id="{family}">{family}</h2>')
            out.write('<div class="scroll"><table class="case-details"><thead><tr><th>协议 / 版本</th><th>用例</th>'
                      '<th>直连</th><th>网关</th><th>判定与证据</th></tr></thead><tbody>')
            for r in cases:
                p = f'{r["protocol"] or "—"} {r["version"] or ""}'
                suite = SUITES.get(r['suite'], r['suite'])
                out.write(f'<tr><td>{enc(p)}</td><td>{enc(suite)} / {enc(r["case"])}</td><td>{request(r["direct"])}</td><td>{request(r["gateway"])}</td>'
                          f'<td><strong class="{r["status"]}">{LABELS[r["status"]]}</strong><details><summary>对照证据</summary>直连{detail(r["direct"])}网关{detail(r["gateway"])}</details></td></tr>')
            out.write('</tbody></table></div>')
        out.write('<details class="report-notes"><summary>报告说明</summary>'
                  f'<p>同协议、同一隔离 Mock。执行档：{enc(report["profile"])}；验收口径：{enc(report["acceptancePolicy"])}；'
                  f'选测能力：{enc("、".join(report["selectedCapabilities"]) or "无")}。不证明真实模型能力或权限。</p>')
        if report.get('reclassified'):
            out.write(f'<p>复算既有证据，未重新发包。原始跑测开始：{enc(report["startedAt"])}。</p>')
        if report.get('coverage'):
            out.write('<p><a href="coverage.json">旧版逐条覆盖映射</a></p>')
        out.write('<p>不在本轮范围：' + enc('；'.join(report['excluded'])) + '</p></details></body></html>\n')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory', type=Path)
    p.add_argument('--reclassified', action='store_true', help='标记本报告是对既有证据的离线复算。')
    args = p.parse_args()
    root = args.directory
    session = read(root / 'session.json')
    header = read(root / 'headers.json')
    bodies = read(root / 'client.jsonl', lines=True)
    if not session or not header or not bodies:
        p.error('Missing session or client evidence.')
    logs_path = root / 'mock-evidence.log'
    with logs_path.open(encoding='utf-8') as log:
        rows = list(header_pairs(header, log))
    rows.extend(body_pairs(bodies, evidence(logs_path, 'EXPANDED'), evidence(logs_path, 'TOOL')))
    order = {'fail': 0, 'unverified': 1, 'observed': 2, 'pass': 3}
    rows.sort(key=lambda r: (order[r['status']], r['suite'], r['protocol'] or '', r['version'] or '', r['case']))
    selected = session['capabilities']
    profile = session.get('profile', 'core')
    coverage = read(root / 'coverage.json')
    missing = missing_mappings(coverage, rows)
    if missing:
        raise ValueError(f'Complete profile missing {len(missing)} historical coverage mappings.')
    report = {'startedAt': session['startedAt'], 'scope': session['scope'], 'profile': profile, 'acceptancePolicy': POLICY,
              'reclassified': args.reclassified,
              'targets': session['targets'], 'thinkingTargets': session['thinkingTargets'],
              'coverage': Counter(r['disposition'] for r in coverage),
              'selectedCapabilities': selected, 'excluded': [*(r for r in EXCLUDED if profile != 'full' or r != '非代表性参数组合和并发压测'),
                                                            *(f'未选择能力 {c}' for c in CAPABILITIES if c not in selected)],
              'counts': Counter(r['status'] for r in rows), 'cases': rows}
    with (root / 'report.json').open('x', encoding='utf-8') as out:
        json.dump(report, out, ensure_ascii=False, indent=2)
        out.write('\n')
    write_report(root / 'report.html', report)
    print(dict(report['counts']))
    return int(any(r['status'] in ('fail', 'unverified') for r in rows))


if __name__ == '__main__':
    raise SystemExit(main())
