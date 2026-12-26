#!/usr/bin/env python3
"""复用三条已发布的隔离路线，执行直接 Mock / 网关 Header 契约对照。"""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from slbench.config import BenchBlocked, load_env
from slbench.gateway import AgioneClient
from slbench.header_fixture_probe import probe
from slbench.tool_fixture_provision import NAMESPACE, prepare_provisioner


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mock-base-url', required=True)
    parser.add_argument('--direct-base-url', help='可选：如在 Mock 主机运行，使用本地监听地址直连。')
    parser.add_argument('--run', action='store_true')
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    if args.run and (not args.report or args.report.exists()):
        parser.error('--run requires a new --report file')
    direct = args.direct_base_url or args.mock_base_url
    if args.direct_base_url:
        url = urlsplit(direct)
        if (url.scheme not in ('http', 'https') or url.hostname not in ('127.0.0.1', '::1')
                or url.username or url.password or url.query or url.fragment or url.path not in ('', '/')):
            parser.error('--direct-base-url must be a loopback origin without user info')
    try:
        env = load_env()
        client = AgioneClient(env, require_inference=args.run)
        targets = prepare_provisioner(client, env, args.mock_base_url, False).provision()
        if not args.run:
            return 0
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with args.report.open('x', encoding='utf-8') as out:
            report = {'recordedAt': datetime.now(timezone.utc).isoformat(), 'namespace': NAMESPACE,
                      'cases': probe(client, targets, direct, env['MODEL_TESTER_TOOL_FIXTURE_UPSTREAM_KEY'])}
            json.dump(report, out, ensure_ascii=False, indent=2)
            out.write('\n')
        print(f'Header probe evidence: {args.report}')
        return 0
    except (BenchBlocked, OSError, ValueError) as exc:
        print(f'[BLOCKED] {exc}')
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
