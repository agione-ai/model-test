#!/usr/bin/env python3
"""仅对账本轮 Header probe nonce；缺失收包证据不会误报为网关剥离。"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from slbench.header_fixture_probe import evaluate, parse_evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('probe', type=Path)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    source = json.loads(args.probe.read_text(encoding='utf-8'))
    if not source.get('cases'):
        parser.error('probe case list is empty')
    nonce = {c[side]['nonce'] for c in source['cases'] for side in ('direct', 'gateway')}
    evidence = parse_evidence(sys.stdin, nonce)
    cases = [evaluate(case, evidence) for case in source['cases']]
    counts = Counter(row['status'] for case in cases for row in case['assertions'])
    with args.report.open('x', encoding='utf-8') as out:
        json.dump({**source, 'counts': counts, 'cases': cases}, out, ensure_ascii=False, indent=2)
        out.write('\n')
    print(dict(counts))
    return 2 if counts['blocked'] or counts['unverified'] else int(bool(counts['fail']))


if __name__ == '__main__':
    raise SystemExit(main())
