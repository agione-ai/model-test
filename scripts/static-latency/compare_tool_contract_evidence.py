#!/usr/bin/env python3
"""从部署日志提取指定 run 的脱敏证据并比较路径，缺日志不当作参数丢失。"""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import sys

from slbench.tool_fixture_provision import SPECS


def pointer(path, key):
    return f'{path}/{str(key).replace("~", "~0").replace("/", "~1")}'


def compare(sent, received, path=''):
    if type(sent) is not type(received):
        return [{'path': path, 'kind': 'type', 'sent': sent, 'received': received}]
    if isinstance(sent, dict):
        diffs = []
        for k in sorted(sent.keys() | received.keys()):
            if k not in sent:
                diffs.append({'path': pointer(path,k), 'kind': 'added', 'received': received[k]})
            elif k not in received:
                diffs.append({'path': pointer(path,k), 'kind': 'missing', 'sent': sent[k]})
            else:
                diffs.extend(compare(sent[k], received[k], pointer(path,k)))
        return diffs
    if isinstance(sent, list):
        if len(sent) != len(received):
            return [{'path': path, 'kind': 'array_length', 'sent': len(sent), 'received': len(received)}]
        return [item for i, (a,b) in enumerate(zip(sent,received)) for item in compare(a,b,pointer(path,i))]
    if path.endswith('/arguments') and isinstance(sent, str):
        try:
            return compare(json.loads(sent), json.loads(received), path)
        except ValueError:
            pass
    return [] if sent == received else [{'path': path, 'kind': 'changed', 'sent': sent, 'received': received}]


def analyze(report, events):
    rows = []
    for run in report['runs']:
        candidates = iter(events.get(run['nonce'], []))
        for case in run['cases']:
            row = {'protocol': run['protocol'], 'nonce': run['nonce'], 'case': case['case'], 'http': case['http'],
                   'assertionPass': case['pass']}
            rows.append(row)
            stage = 'call' if case['case'] == 'call' else 'result'
            event = next(candidates,None)
            if event is None or event.get('stage') != stage or len(events[run['nonce']]) != len(run['cases']):
                row['capture'] = 'missing_or_ambiguous'
                continue
            row['capture'] = 'recorded'
            row['fixtureOutcome'] = event['outcome']
            diffs = compare(case['sent'], event['body'])
            if run.get('anthropicVersion') != event.get('anthropicVersion'):
                diffs.append({'path': '/headers/anthropic-version', 'kind': 'changed',
                              'sent': run.get('anthropicVersion'), 'received': event.get('anthropicVersion')})
            for diff in diffs:
                if diff['path'] == '/model' and diff.get('received') == SPECS[run['protocol']].model:
                    diff['kind'] = 'expected_route_mapping'
            row['differences'] = diffs
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('report', type=Path)
    args = p.parse_args()
    report = json.loads(args.report.read_text())
    wanted = {r['nonce'] for r in report['runs']}
    events = defaultdict(list)
    for line in sys.stdin:
        if 'TOOL_FIXTURE_EVIDENCE ' not in line:
            continue
        try:
            entry = json.loads(line.split('TOOL_FIXTURE_EVIDENCE ',1)[1])
        except ValueError:
            continue
        if entry.get('nonce') in wanted:
            events[entry['nonce']].append(entry)
    rows = analyze(report, events)
    print(json.dumps(rows, ensure_ascii=False, indent=2))
    return 0 if rows and all(row.get('capture') == 'recorded' and row['assertionPass'] and not any(
        d['kind'] != 'expected_route_mapping' for d in row['differences']) for row in rows) else 1


if __name__ == '__main__':
    raise SystemExit(main())
