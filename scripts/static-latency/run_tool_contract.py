#!/usr/bin/env python3
"""发布或复用三个私有直连夹具，并运行合成工具回填。"""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from slbench.config import BenchBlocked, load_env
from slbench.gateway import AgioneClient
from slbench.tool_fixture_probe import probe
from slbench.tool_fixture_provision import NAMESPACE, prepare_provisioner


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mock-base-url', required=True)
    parser.add_argument('--apply', action='store_true', help='缺失时创建三条隔离直连并提交审核；不自动审核。')
    parser.add_argument('--run', action='store_true', help='发推理请求，可能消耗测试额度。')
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    if args.run and not args.report:
        parser.error('--run requires --report')
    if args.report and args.report.exists():
        parser.error('--report must name a new file')
    try:
        env = load_env()
        client = AgioneClient(env, require_inference=args.run)
        targets = prepare_provisioner(client, env, args.mock_base_url, args.apply).provision()
        if not args.run:
            return 0
        payload = {'namespace': NAMESPACE, 'recordedAt': datetime.now(timezone.utc).isoformat(), 'targets': targets,
                   'runs': []}
        # 独占创建报告，防止覆盖已完成的其他轮次。
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with args.report.open('x', encoding='utf-8') as out:
            for slug, meta in targets.items():
                payload['runs'].append(probe(client, slug, meta['model']))
            payload['runs'].append(probe(client, 'messages', targets['messages']['model'], '2026-10-21'))
            json.dump(payload, out, ensure_ascii=False, indent=2)
            out.write('\n')
        print(f'Probe report: {args.report}')
        return 0 if all(len(r['cases']) == 4 and all(c['pass'] for c in r['cases']) for r in payload['runs']) else 1
    except (BenchBlocked, OSError, ValueError) as exc:
        print(f'[BLOCKED] {exc}')
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
