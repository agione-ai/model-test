#!/usr/bin/env python3
"""配对归档同协议接口证据：隔离对照、网关差异与不适用分别记账。"""
import argparse
from collections import Counter, defaultdict
from html import escape
import json
from pathlib import Path

from render_expanded_contract_report import analyze
from render_protocol_contract_report import evidence, read
from slbench.header_fixture_probe import evaluate, parse_evidence
from slbench.interface_profile import CAPABILITIES

LABELS = {'pass': '通过', 'fail': '接口差异', 'unverified': '未验证'}
SUITES = {'headers': '双向 Header', 'body': '请求体与标准响应', 'terminal': 'Responses 截断终态',
          'tools': '工具调用与回填', 'structured': '结构化输出', 'png': '内联 PNG',
          'reasoning-parameters': '思考参数', 'reasoning-wire': '思考响应及回填', 'reasoning-preflight': '思考路由回读'}
EXCLUDED = ('发布、草稿和审核流程', '默认值后台配置流程、平台额度策略', '缓存专项与 store、T079',
            '后台任务、会话资源管理、托管工具', '真实 Beta 权限与真实能力认证', '聚合和跨协议转换',
            '文件、音频、供应商媒体识别', '非代表性参数组合和并发压测')


def header_pairs(cases, lines):
    nonces = {r[side]['nonce'] for r in cases for side in ('direct', 'gateway')}
    received = parse_evidence(lines, nonces)
    for case in cases:
        checked = evaluate(case, received)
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


def body_pairs(cases, logs):
    pairs = defaultdict(dict)
    for raw in cases:
        suite = raw['suite']
        base = (suite, raw.get('protocol'), raw.get('version'), raw['case'])
        entry = raw.get('entry', 'gateway')
        item = analyze(raw, logs)
        item['contentType'] = raw.get('contentType')
        if 'wireTerminals' in raw:
            item['wireTerminals'] = raw['wireTerminals']
            item['wireErrorCodes'] = raw.get('wireErrorCodes', [])
        if 'doneSentinel' in raw:
            item['observations'].append({'path': 'response/sse/[DONE]', 'actual': raw['doneSentinel']})
        if raw.get('clientCheck') and raw.get('contentType') != raw.get('expectedContentType'):
            item['status'] = 'fail'
            item['checks'].append({'path': 'response/content-type', 'expected': raw.get('expectedContentType'), 'actual': raw.get('contentType')})
        if raw.get('errorCode') is not None:
            item['errorCode'] = raw['errorCode']
        if entry in pairs[base]:
            raise ValueError(f'Duplicate baseline or gateway result: {base!r}')
        pairs[base][entry] = item
    for (suite, slug, version, name), sides in pairs.items():
        yield aggregate(suite, slug, version, name, sides)


def aggregate(suite, slug, version, name, sides):
    d, g = sides.get('direct'), sides.get('gateway')
    if not d or not g or d['status'] != 'pass' or g['status'] not in ('pass', 'fail'):
        verdict = 'unverified'
    else:
        verdict = g['status']
    return {'suite': suite, 'protocol': slug, 'version': version, 'case': name, 'status': verdict, 'direct': d, 'gateway': g}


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
        keys = ('checks', 'observations', 'headers', 'error', 'errorCode', 'wireTerminals', 'wireErrorCodes')
        return '<pre>' + enc({k: row[k] for k in keys if row.get(k)}) + '</pre>'

    with path.open('x', encoding='utf-8') as out:
        out.write('''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>场景 3 · 接口兼容性对照</title><style>body{font:15px system-ui;color:#192638;background:#f7f9fc;margin:2rem}table{border-collapse:collapse;background:white;width:100%}th,td{padding:.55rem;border:1px solid #dce4ee;vertical-align:top;text-align:left}code,pre{white-space:pre-wrap;overflow-wrap:anywhere}.scroll{overflow:auto}.fail{color:#a42432}.pass{color:#156339}.unverified{color:#84500f}summary{cursor:pointer}</style></head><body><h1>场景 3 · AGIOne 接口兼容性对照</h1><p>同协议、同一隔离 Mock：每行比较直连与经网关。仅允许必要的凭据替换、请求 ID 重建、模型路由别名等预期变换；不比较合成 nonce 字面值。未使用能力和非接口事项不计失败。</p>''')
        out.write('<p><strong>' + enc(' · '.join(f'{LABELS[k]} {report["counts"].get(k, 0)}' for k in LABELS)) + '</strong></p>')
        out.write(f'<p>选测能力：{enc("、".join(report["selectedCapabilities"]) or "无")}。本轮仅为 Mock 上游，不证明生产模型或权限。</p>')
        out.write('<div class="scroll"><table><thead><tr><th>协议 / 版本</th><th>用例</th><th>直连</th><th>网关</th><th>判定与证据</th></tr></thead><tbody>')
        for r in report['cases']:
            p = f'{r["protocol"] or "—"} {r["version"] or ""}'
            suite = SUITES.get(r['suite'], r['suite'])
            out.write(f'<tr><td>{enc(p)}</td><td>{enc(suite)} / {enc(r["case"])}</td><td>{request(r["direct"])}</td><td>{request(r["gateway"])}</td>'
                      f'<td><strong class="{r["status"]}">{LABELS[r["status"]]}</strong><details><summary>对照证据</summary>直连{detail(r["direct"])}网关{detail(r["gateway"])}</details></td></tr>')
        out.write('</tbody></table></div><h2>不在本轮范围</h2><p>' + enc('；'.join(report['excluded'])) + '</p></body></html>\n')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory', type=Path)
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
    rows.extend(body_pairs(bodies, evidence(logs_path, 'EXPANDED')))
    rows.sort(key=lambda r: (r['status'] == 'pass', r['suite'], r['protocol'] or '', r['version'] or '', r['case']))
    selected = session['capabilities']
    report = {'startedAt': session['startedAt'], 'scope': session['scope'], 'targets': session['targets'], 'thinkingTargets': session['thinkingTargets'],
              'selectedCapabilities': selected, 'excluded': [*EXCLUDED, *(f'未选择能力 {c}' for c in CAPABILITIES if c not in selected)],
              'counts': Counter(r['status'] for r in rows), 'cases': rows}
    with (root / 'report.json').open('x', encoding='utf-8') as out:
        json.dump(report, out, ensure_ascii=False, indent=2)
        out.write('\n')
    write_report(root / 'report.html', report)
    print(dict(report['counts']))
    return int(any(r['status'] != 'pass' for r in rows))


if __name__ == '__main__':
    raise SystemExit(main())
