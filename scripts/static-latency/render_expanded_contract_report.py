#!/usr/bin/env python3
"""离线对账 P0–P2 证据，区分网关前置拒绝、出站差异、上游拒绝和证据缺失。"""
import argparse
import json
from pathlib import Path

from render_protocol_contract_report import entry, evidence, issue, read, write_html
from slbench.tool_fixture_provision import SPECS


def analyze(raw, captures):
    name = raw['case']
    scenario = raw.get('scenario', '')
    suite = raw.get('suite') or ('parameters' if scenario == 'expand-params' else 'multi-tools' if scenario.startswith('expand-multi')
                                 else 'responses-state' if scenario == 'expand-conflict' else 'content')
    if 'status' in raw:
        return entry(suite, name, raw, raw['status'], [issue('stage', 'verified', raw.get('reason') or raw.get('drift'))] if raw['status'] not in ('pass', 'observed') else [],
                     [issue('publication', 'Current published configuration', {k: raw[k] for k in ('model', 'rootId', 'revisionRole', 'version', 'draftVersion', 'draftAuditStatus', 'modelStatus', 'auditStatus', 'supportReasoning', 'submitted', 'savedDraft', 'errorType') if k in raw})]
                     if suite in ('publication', 'reasoning-publication', 'draft-publication')
                     else [issue('discovery', 'read-only evidence', raw.get('reason'))] if raw['status'] == 'observed' else [])
    if raw.get('blocked') or raw.get('transportError'):
        return entry(suite, name, raw, 'blocked', [issue('execution', 'completed', raw.get('blocked') or raw.get('transportError'))])
    matches = [r for r in captures.get(raw['nonce'], []) if r.get('code') == SPECS[raw['protocol']].code and r.get('scenario') == scenario]
    error = raw.get('expectedErrorPath')
    notes = [issue('response/error', error, {'param': raw.get('errorParam'), 'code': raw.get('errorCode'),
                                          'pathNamed': raw.get('publicPathMatched')})] if error else []
    if 'capabilityEnabled' in raw:
        notes.append(issue('fixture/capability', 'supportReasoning test profile', raw['capabilityEnabled']))
    if not matches:
        if error and raw['entry'] == 'gateway' and raw.get('clientCheck'):
            # 只证明 400 且公开了预期字段，不把没有 Mock 日志直接当成确定的网关前置拒绝。
            return entry(suite, name, raw, 'unverified', [issue('mock/receipt', 'correlate before/after dispatch', 0)], notes)
        return entry(suite, name, raw, 'unverified',
                     [issue('mock/receipt', 'matching receipt', {'count': 0, 'http': raw.get('http')})], notes)
    issues = []
    for index, capture in enumerate(matches, 1):
        for key, expected in raw.get('expected', {}).items():
            actual = capture.get('observed', {}).get(key, '[absent]')
            if type(expected) is not type(actual) or expected != actual:
                issues.append(issue(f'mock/{index}/{key}', expected, actual))
        if capture.get('errorParam') != error:
            issues.append(issue(f'mock/{index}/errorParam', error, capture.get('errorParam')))
    if not raw.get('clientCheck'):
        issues.append(issue('response', {'http': raw.get('expectedHttp', 400), 'publicPath': raw.get('expectPublicPath', True)}
                            if error else '200 + expected synthetic behavior',
                            {'http': raw.get('http'), 'contentType': raw.get('contentType'), 'usageObserved': raw.get('usageObserved'),
                             **({'wireTerminals': raw['wireTerminals']} if 'wireTerminals' in raw else {})}))
    return entry(suite, name, raw, 'fail' if issues else 'pass', issues, notes)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('client', type=Path)
    p.add_argument('mock_logs', type=Path)
    p.add_argument('--html', type=Path, required=True)
    p.add_argument('--json', type=Path, required=True)
    args = p.parse_args()
    source = read(args.client, lines=True)
    if not source:
        p.error('no recorded cases')
    logs = evidence(args.mock_logs, 'EXPANDED')
    rows = [analyze(r, logs) for r in source]
    with args.json.open('x', encoding='utf-8') as out:
        json.dump(rows, out, ensure_ascii=False, indent=2)
        out.write('\n')
    write_html(args.html, rows, expanded=True)
    return int(any(r['status'] not in ('pass', 'observed') for r in rows))


if __name__ == '__main__':
    raise SystemExit(main())
