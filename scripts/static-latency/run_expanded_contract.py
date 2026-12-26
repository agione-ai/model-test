#!/usr/bin/env python3
"""场景 3 P0–P2 增量：复用只读基线路由，另可提交新的配置变体等待审核。"""
import argparse
import json
import os
from pathlib import Path
from uuid import uuid4

from slbench.config import BenchBlocked, load_env
from slbench.closure_cases import closure_probe, reasoning_probe
from slbench.closure_draft import draft_check
from slbench.closure_discovery import management_endpoint_probes
from slbench.expanded_cases import Case
from slbench.expanded_probe import call, marker, probe
from slbench.expanded_publication import publication
from slbench.feature_fixture_probe import body_for
from slbench.gateway import AgioneClient
from slbench.tool_fixture_provision import prepare_provisioner
from slbench.tool_fixture_provision import SPECS


BLOCKED = {
    'publication/runtime_default_configuration': 'v2_publish_dto_does_not_accept_legacy_runtime_config',
    'publication/draft_isolation_republish': 'requires_manual_review_and_an_approved_revision_round_trip',
    'tools/hosted_provider_execution': 'requires_real_route_capability_budget_and_authorization',
    'responses/background_query_cancel': 'requires_a_route_with_proven_background_and_management_endpoints',
    'responses/conversation_lifecycle': 'requires_a_route_with_proven_conversation_management_endpoints',
    'media_and_schema/real_behavior': 'requires_verified_real_model_capabilities_and_budget',
    'versioning/real_beta_entitlement': 'requires_the_actual_provider_version_and_beta_entitlement',
    'routing/aggregate_or_protocol_conversion': 'requires_separate_validated_aggregate_or_conversion_route',
    'headers/ratelimit_quota_contract': 'response_quota_header_policy_not_declared',
    'schema/truncation_or_refusal': 'requires_reproducible_terminal_behavior_fixture_or_real_route',
}


def active_config_probes(client, origin, key, row, draft=False):
    slug, model = row['protocol'], row['model']
    for name, params, expected in (
        ('no_implicit_default', {}, {'top_p': '[absent]'}),
        ('condition_active', {'expand_gate': True, 'expand_value': 0.6}, {'top_p': 0.6, 'expand_value': '[absent]'}),
        ('condition_inactive', {'expand_gate': False, 'expand_value': 0.6}, {'top_p': '[absent]', 'expand_value': '[absent]'}),
    ):
        if draft:
            expected = {**expected, 'temperature': '[absent]'}
        version = '2023-06-01' if slug == 'messages' else None
        nonce = uuid4().hex
        purpose = 'expand-params'
        result = call(client, slug, version, Case(name, purpose, {**body_for(slug, model, marker(purpose, nonce)), **params}, expected),
                      nonce, 'gateway', origin, key)[0]
        yield {**result, 'suite': 'draft-publication' if draft else 'publication', 'model': model, 'modelVersion': row.get('version')}


def closure_rows(manager, key, targets, args):
    client, origin = manager.client, manager.mock_base
    if args.run:
        yield from closure_probe(client, origin, key, targets)
        yield from management_endpoint_probes(client)
    for variant in publication(manager, targets):
        draft = draft_check(manager, variant, args.save_isolated_drafts)
        yield draft
        if draft['status'] == 'pass' and args.run:
            yield from active_config_probes(client, origin, key, variant, draft=True)
    for enabled in publication(manager, targets, args.submit_publication, reasoning=True):
        yield enabled
        if not args.run:
            continue
        slug = enabled['protocol']
        base = targets[slug]
        config = client.call('provider', f"/v2/models/detail/{base['rootId']}")
        if (config.get('revisionRole'), config.get('modelStatus'), config.get('auditStatus'), config.get('supportReasoning')) == ('CURRENT', 3, 1, 0):
            yield from reasoning_probe(client, origin, key, slug, False, base['model'])
        else:
            yield {'suite': 'reasoning-parameters', 'case': 'disabled_variant', 'protocol': slug,
                   'status': 'blocked', 'reason': 'reasoning_disabled_baseline_not_verified'}
        yield from reasoning_probe(client, origin, key, slug, True, SPECS[slug].model, entry='direct')
        if enabled['status'] == 'pass':
            yield from reasoning_probe(client, origin, key, slug, True, enabled['model'])
    for name, reason in BLOCKED.items():
        if name == 'schema/truncation_or_refusal':
            continue
        if name == 'publication/draft_isolation_republish':
            name, reason = 'publication/republish_activation', 'saved_draft_not_submitted_requires_separate_review'
        yield {'suite': 'remaining', 'case': name, 'status': 'blocked', 'reason': reason}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mock-base-url', required=True)
    p.add_argument('--report', type=Path, required=True)
    p.add_argument('--run', action='store_true', help='只用已发布的隔离 Mock 进行推理。')
    p.add_argument('--submit-publication', action='store_true', help='仅提交不存在的独立配置变体；不审核、不覆盖。')
    p.add_argument('--closure', action='store_true', help='仅补跑隔离终态、错误路径、草稿和思考模式。')
    p.add_argument('--save-isolated-drafts', action='store_true', help='只为本套件配置变体新建草稿，不提交审核。')
    args = p.parse_args()
    if args.save_isolated_drafts and not args.closure:
        p.error('--save-isolated-drafts requires --closure')
    try:
        env = load_env()
        if (args.submit_publication or args.save_isolated_drafts) and env.get('AGIONE_ISOLATED_TEST') != '1':
            raise BenchBlocked('Submitting isolated models or saving drafts requires AGIONE_ISOLATED_TEST=1.')
        client = AgioneClient(env, require_inference=args.run)
        manager = prepare_provisioner(client, env, args.mock_base_url, False)
        targets = manager.provision()
        key = env['MODEL_TESTER_TOOL_FIXTURE_UPSTREAM_KEY']
        if args.run and key == client.model_key:
            raise BenchBlocked('Caller and Mock upstream credentials must be distinct.')
        os.umask(0o077)
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with args.report.open('x', encoding='utf-8', buffering=1) as out:
            def append(row):
                out.write(json.dumps(row, ensure_ascii=False) + '\n')
            if args.closure:
                for row in closure_rows(manager, key, targets, args):
                    append(row)
                return 0
            for variant in publication(manager, targets, args.submit_publication):
                append(variant)
                if variant['status'] == 'pass' and args.run:
                    for result in active_config_probes(client, args.mock_base_url, key, variant):
                        append(result)
            if args.run:
                for row in probe(client, args.mock_base_url, key, targets):
                    append(row)
            for name, reason in BLOCKED.items():
                append({'suite': 'remaining', 'case': name, 'status': 'blocked', 'reason': reason})
        return 0
    except (BenchBlocked, ValueError, KeyError, OSError) as exc:
        print(f'[BLOCKED] {exc}')
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
