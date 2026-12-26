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
from slbench.feature_fixture_probe import probe, probe_cache
from slbench.gateway import AgioneClient, normalized_url
from slbench.tool_fixture_provision import NAMESPACE, SPECS


def targets(client, origin, cache_policy_only=False):
    try:
        p = urlsplit(origin)
        ip = ipaddress.IPv4Address(p.hostname or '')
    except ValueError as e:
        raise BenchBlocked('The Mock origin must use a private IPv4 address.') from e
    if (p.scheme not in ('http', 'https') or not ip.is_private or ip.is_loopback or p.path not in ('', '/')
            or p.username is not None or p.query or p.fragment):
        raise BenchBlocked('Pass the approved private Mock origin without credentials, query, or path.')
    requested = {f'{NAMESPACE}-{slug}': slug for slug in SPECS if not cache_policy_only or slug != 'messages'}
    if cache_policy_only:
        requested.update({f'{NAMESPACE}-{slug}-cache': f'{slug}-cache' for slug in ('chat', 'responses')})
    routes = {}
    bindings = {}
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
        spec = SPECS[slug.removesuffix('-cache')]
        wanted = normalized_url(f'{origin.rstrip("/")}/mocker/{spec.code}')
        state = (detail.get('revisionRole'), detail.get('modelStatus'), detail.get('auditStatus'))
        if (detail.get('routingMode') != 'DIRECT' or state != ('CURRENT', 3, 1)
                or detail.get('providerModelId') != spec.model or normalized_url(detail.get('apiBase')) != wanted):
            raise BenchBlocked(f'{name}: not a confirmed published direct fixture; inference not sent.')
        if cache_policy_only:
            bindings[slug] = cache_binding(detail, spec, name, slug.endswith('-cache'))
        routes[slug] = name
    if set(routes) != set(requested.values()):
        raise BenchBlocked('One or more isolated fixture models are missing; inference not sent.')
    if cache_policy_only:
        for slug in ('chat', 'responses'):
            if bindings[slug] != bindings[f'{slug}-cache']:
                raise BenchBlocked(f'{slug}: the cache groups do not share the same Mock binding; inference not sent.')
    return routes


def cache_binding(detail, spec, name, configured):
    protocols = detail.get('protocols') or []
    if (detail.get('isPublic') != 0 or not detail.get('endpointId') or not detail.get('credentialEndpointBindingId')
            or len(protocols) != 1 or protocols[0].get('protocolId') != spec.agione_protocol_id
            or protocols[0].get('endpoint') != spec.agione_endpoint_path):
        raise BenchBlocked(f'{name}: unexpected private fixture protocol or binding.')
    config = protocols[0].get('inputConfig') or []
    config = json.loads(config) if isinstance(config, str) else config
    if not isinstance(config, list) or any(not isinstance(x, dict) for x in config):
        raise BenchBlocked(f'{name}: invalid protocol input configuration.')
    # 声明组固定为已核对的同名配置；不自动发布或更改用户路线。
    key_config = [x for x in config if 'prompt_cache_key' in (x.get('code'), x.get('apiCode'))]
    if configured:
        if len(key_config) != 1 or key_config[0].get('code') != 'prompt_cache_key' \
                or key_config[0].get('apiCode') not in (None, '', 'prompt_cache_key') \
                or 'enabledWhen' in (key_config[0].get('props') or {}):
            raise BenchBlocked(f'{name}: expected an unconditional same-name cache declaration.')
    elif key_config:
        raise BenchBlocked(f'{name}: expected an undeclared control route.')
    return str(detail['endpointId']), str(detail['credentialEndpointBindingId'])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mock-base-url', required=True)
    p.add_argument('--report', required=True, type=Path)
    p.add_argument('--run', action='store_true', help='发出受控 Mock 请求（可能产生隔离租户测试用量）')
    p.add_argument('--cache-policy-only', action='store_true', help='仅跑 OpenAI 默认透传、已有配置对照与合成拒绝')
    args = p.parse_args()
    if args.report.exists():
        p.error('--report must name a new file')
    try:
        client = AgioneClient(load_env(), require_inference=args.run)
        routes = targets(client, args.mock_base_url, args.cache_policy_only)
        if not args.run:
            print(json.dumps(routes)); return 0
        os.umask(0o077)
        args.report.parent.mkdir(parents=True, exist_ok=True)
        rows = []
        with args.report.open('x', encoding='utf-8') as report:
            suites = cache_suites(client, routes) if args.cache_policy_only else feature_suites(client, routes)
            for suite in suites:
                rows.extend(suite)
                report.seek(0)
                json.dump({'timestamp': datetime.now(timezone.utc).isoformat(), 'targets': routes, 'cases': rows}, report, indent=2)
                report.truncate()
                report.flush()
        expected = 18 if args.cache_policy_only else 43
        print(f'{sum(x["passed"] for x in rows)}/{len(rows)} passed, expected {expected}; report: {args.report}')
        return 0 if len(rows) == expected and all(row['passed'] for row in rows) else 1
    except (BenchBlocked, OSError, ValueError) as e:
        print(f'[BLOCKED] {e}')
        return 2


def cache_suites(client, routes):
    for slug in ('chat', 'responses'):
        yield probe_cache(client, slug, routes[slug], policy_suite=True)
        yield probe_cache(client, slug, routes[f'{slug}-cache'], reference=True, policy_suite=True)


def feature_suites(client, routes):
    for slug in SPECS:
        for version in ('2023-06-01', '2026-10-21') if slug == 'messages' else ('2023-06-01',):
            yield probe(client, slug, routes[slug], version)


if __name__ == '__main__':
    raise SystemExit(main())
