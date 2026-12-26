#!/usr/bin/env python3
"""场景 3：同协议、同一 Mock 的直连/AGIOne 接口对照，不发布、不改路由。"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path

from slbench.config import BenchBlocked, load_env
from slbench.expanded_publication import publication
from slbench.gateway import AgioneClient
from slbench.header_fixture_probe import SCENARIOS, probe
from slbench.interface_full_profile import descriptive_mapping, frozen_matrix, run_legacy
from slbench.interface_profile import CAPABILITIES, HEADER_SCENARIOS, full_content, reasoning_comparison, representative
from slbench.tool_fixture_provision import prepare_provisioner


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mock-base-url', required=True)
    parser.add_argument('--output', type=Path, required=True, help='未存在的报告目录。')
    parser.add_argument('--capability', choices=CAPABILITIES, action='append', default=[], help='只对实际使用的能力重复指定。')
    parser.add_argument('--profile', choices=('core', 'full'), default='core', help='完整档启用全部接口能力并补旧边界。')
    parser.add_argument('--run', action='store_true', help='只读预检后向已验证的隔离路线发出测试请求。')
    args = parser.parse_args()
    if args.output.exists():
        parser.error('--output must be a new directory')
    selected = tuple(sorted(CAPABILITIES if args.profile == 'full' else set(args.capability)))
    try:
        jobs, mapping = frozen_matrix() if args.profile == 'full' else ([], [])
        env = load_env()
        client = AgioneClient(env, require_inference=args.run)
        key = env.get('MODEL_TESTER_TOOL_FIXTURE_UPSTREAM_KEY', '')
        if args.run and key == client.model_key:
            raise BenchBlocked('Caller and Mock upstream credentials must be distinct.')
        manager = prepare_provisioner(client, env, args.mock_base_url, False)
        targets = manager.provision()
        try:
            thinking = list(publication(manager, targets, reasoning=True)) if 'reasoning' in selected else []
        except BenchBlocked:
            thinking = [{'protocol': 'chat', 'status': 'blocked'}, {'protocol': 'responses', 'status': 'blocked'},
                        {'protocol': 'messages', 'status': 'blocked'}]  # 不影响核心套件继续运行。
        if not args.run:
            return 0
        os.umask(0o077)
        args.output.mkdir(parents=True, exist_ok=False)
        session = {'startedAt': datetime.now(timezone.utc).isoformat(), 'capabilities': selected, 'profile': args.profile,
                   'scope': 'same-protocol-private-mock', 'targets': targets,
                   'thinkingTargets': [{k: r[k] for k in ('protocol', 'model', 'rootId', 'version', 'status', 'reason') if k in r} for r in thinking]}
        (args.output / 'session.json').write_text(json.dumps(session, indent=2) + '\n', encoding='utf-8')
        if jobs:
            (args.output / 'coverage.json').write_text(json.dumps([*mapping, *descriptive_mapping()], indent=2) + '\n',
                                                       encoding='utf-8')
        with (args.output / 'headers.json').open('x', encoding='utf-8') as out:
            json.dump(probe(client, targets, args.mock_base_url, key,
                            scenarios=SCENARIOS if jobs else HEADER_SCENARIOS), out, ensure_ascii=False, indent=2)
        with (args.output / 'client.jsonl').open('x', encoding='utf-8', buffering=1) as out:
            for row in representative(client, args.mock_base_url, key, targets, selected):
                out.write(json.dumps(row, ensure_ascii=False) + '\n')
            for row in reasoning_comparison(client, args.mock_base_url, key, thinking):
                out.write(json.dumps(row, ensure_ascii=False) + '\n')
            if jobs:
                for row in full_content(client, args.mock_base_url, key, targets):
                    out.write(json.dumps(row, ensure_ascii=False) + '\n')
                for row in run_legacy(client, args.mock_base_url, key, targets, jobs):
                    out.write(json.dumps(row, ensure_ascii=False) + '\n')
        return 0
    except (BenchBlocked, OSError, ValueError, KeyError) as exc:
        print(f'[BLOCKED] {exc}')
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
