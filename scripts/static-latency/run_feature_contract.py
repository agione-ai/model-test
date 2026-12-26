#!/usr/bin/env python3
"""只在预先发布的隔离 Mock 路由复测四类功能，不写模型配置。"""
import argparse
from datetime import datetime, timezone
import ipaddress
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from slbench.config import BenchBlocked, load_env
from slbench.feature_fixture_probe import probe
from slbench.gateway import AgioneClient, normalized_url
from slbench.tool_fixture_provision import NAMESPACE, SPECS


def targets(client, origin):
    try:
        p = urlsplit(origin)
        ip = ipaddress.IPv4Address(p.hostname or '')
    except ValueError as e:
        raise BenchBlocked('The Mock origin must use a private IPv4 address.') from e
    if (p.scheme not in ('http', 'https') or not ip.is_private or ip.is_loopback or p.path not in ('', '/')
            or p.username is not None or p.query or p.fragment):
        raise BenchBlocked('Pass the approved private Mock origin without credentials, query, or path.')
    requested = {f'{NAMESPACE}-{slug}': slug for slug in SPECS}
    routes = {}
    for row in client.pages('provider', '/v2/models/my'):
        name = row.get('platformModelId')
        if name not in requested:
            continue
        slug = requested[name]
        if slug in routes:
            raise BenchBlocked(f'Ambiguous fixture model: {name}.')
        root = str(row.get('modelsId', ''))
        if not root.isdecimal():
            raise BenchBlocked(f'{name}: missing root model ID.')
        detail = client.call('provider', f'/v2/models/detail/{root}')
        spec = SPECS[slug]
        wanted = normalized_url(f'{origin.rstrip("/")}/mocker/{spec.code}')
        state = (detail.get('revisionRole'), detail.get('modelStatus'), detail.get('auditStatus'))
        if (detail.get('routingMode') != 'DIRECT' or state != ('CURRENT', 3, 1)
                or detail.get('providerModelId') != spec.model or normalized_url(detail.get('apiBase')) != wanted):
            raise BenchBlocked(f'{name}: not a confirmed published direct fixture; inference not sent.')
        routes[slug] = name
    if set(routes) != set(SPECS):
        raise BenchBlocked('One or more isolated fixture models are missing; inference not sent.')
    return routes


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mock-base-url', required=True)
    p.add_argument('--report', required=True, type=Path)
    p.add_argument('--run', action='store_true', help='发出受控 Mock 请求（可能产生隔离租户测试用量）')
    args = p.parse_args()
    if args.report.exists():
        p.error('--report must name a new file')
    try:
        client = AgioneClient(load_env(), require_inference=args.run)
        routes = targets(client, args.mock_base_url)
        if not args.run:
            print(json.dumps(routes)); return 0
        os.umask(0o077)
        args.report.parent.mkdir(parents=True, exist_ok=True)
        rows = []
        with args.report.open('x', encoding='utf-8') as report:
            for slug in SPECS:
                for version in ('2023-06-01', '2026-10-21') if slug == 'messages' else ('2023-06-01',):
                    rows.extend(probe(client, slug, routes[slug], version))
                    report.seek(0)
                    json.dump({'timestamp': datetime.now(timezone.utc).isoformat(), 'targets': routes, 'cases': rows}, report, indent=2)
                    report.truncate()
                    report.flush()
        expected = sum((13 if slug == 'responses' else 10) * (2 if slug == 'messages' else 1) for slug in SPECS)
        print(f'{sum(x["passed"] for x in rows)}/{len(rows)} passed, expected {expected}; report: {args.report}')
        return 0 if len(rows) == expected and all(row['passed'] for row in rows) else 1
    except (BenchBlocked, OSError, ValueError) as e:
        print(f'[BLOCKED] {e}')
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
