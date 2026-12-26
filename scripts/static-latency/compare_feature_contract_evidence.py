#!/usr/bin/env python3
"""按 nonce 将三协议客户端功能验证与 Mock 脱敏收包证据关联。"""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import sys


def cache_policy_verdict(case, evidence):
    """默认透传、已有配置和模拟上游拒绝分别判定，不允许用后一组覆盖默认组。"""
    if evidence is None:
        return 'unverified', False
    seen = evidence['observed']
    present = seen.get('cacheConfigurationPresent')
    if present is False:
        return 'key_missing_at_upstream', False
    if present is not True:
        return 'unverified', False
    key_hash = seen.get('cacheKeySha256')
    if not key_hash:
        return 'key_present_but_value_unverified', False
    if key_hash != case['sentCacheKeySha256']:
        return 'key_changed_before_upstream', False
    if evidence.get('accepted') is False and evidence.get('errorParam') == 'prompt_cache_key' \
            and seen.get('syntheticKeyRejection') is True:
        return 'confirmed_synthetic_upstream_rejection', True
    if evidence.get('accepted') is not True or not case.get('passed'):
        return 'key_forwarded_but_case_not_confirmed', False
    return ('configured_reference_pass' if case['cachePolicyCase'] == 'configured_reference'
            else 'default_passthrough_pass'), False


def compare(case, events):
    out = {**case, 'captureCount': len(events), 'mismatches': []}
    errors = out['mismatches']
    if 'cachePolicyCase' in case:
        verdict, trigger = cache_policy_verdict(case, events[0] if len(events) == 1 else None)
        out.update(cachePolicyVerdict=verdict, fallbackTriggerObserved=trigger)
    if len(events) != 1:
        errors.append({'field': 'capture', 'expected': 1, 'actual': len(events)})
        return out
    evidence = events[0]
    seen = evidence['observed']
    out['observed'] = seen
    if evidence.get('errorParam'):
        out['upstreamErrorParam'] = evidence['errorParam']

    def expect(key, value, actual):
        if value != actual or type(value) is not type(actual):
            errors.append({'field': key, 'expected': value, 'actual': actual})

    expect('scenario', case['scenario'], evidence.get('scenario'))
    expect('accepted', case['expectedSuccess'], evidence.get('accepted'))
    if case.get('version') is not None:
        expect('anthropicVersion', case['version'], evidence.get('anthropicVersion'))
    scenario = case['scenario']
    if scenario == 'schema':
        expect('schemaMatched', case['expectedSuccess'], seen.get('schemaMatched'))
        expect('formatMatched', True, seen.get('formatMatched'))
        if case['protocol'] != 'messages': expect('strict', True, seen.get('strict'))
    if scenario == 'image' and case['expectedSuccess']:
        expect('imageSha256', case['sentSha256'], seen.get('imageSha256'))
        expect('mediaType', 'image/png', seen.get('mediaType'))
    if scenario in ('state-read', 'state-write'):
        mode = case['case'].removeprefix('unknown_').removeprefix('missing_')
        expect('mode', mode, seen.get('mode'))
        if scenario == 'state-read':
            expect('resolved', case['expectedSuccess'], seen.get('resolved'))
            if case['protocol'] == 'responses': expect('sentPriorHistory', False, seen.get('sentPriorHistory'))
        if 'sentReferenceSha256' in case:
            expect('referenceSha256', case['sentReferenceSha256'], seen.get('referenceSha256'))
    if scenario in ('cache', 'cache-reject-key'):
        expect('cacheConfigurationPresent', True, seen.get('cacheConfigurationPresent'))
        expect('cacheConfigurationMatched', True, seen.get('cacheConfigurationMatched'))
        expect('prefixContainerMatched', True, seen.get('prefixContainerMatched'))
        expect('prefixSha256', case['sentPrefixSha256'], seen.get('prefixSha256'))
        expect('cacheKeySha256', case['sentCacheKeySha256'], seen.get('cacheKeySha256'))
        if scenario == 'cache':
            expect('simulatedCacheHit', case['case'] == 'repeat', seen.get('simulatedCacheHit'))
        else:
            expect('syntheticKeyRejection', True, seen.get('syntheticKeyRejection'))
            expect('errorParam', 'prompt_cache_key', evidence.get('errorParam'))
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('report', type=Path)
    args = p.parse_args()
    cases = json.loads(args.report.read_text())['cases']
    accepted = {case['nonce'] for case in cases}
    events = defaultdict(list)
    for line in sys.stdin:
        _, marker, data = line.partition('FEATURE_FIXTURE_EVIDENCE ')
        if not marker:
            continue
        try:
            event = json.loads(data)
        except ValueError:
            continue
        if isinstance(event, dict) and event.get('nonce') in accepted:
            events[event['nonce']].append(event)
    records = [compare(c, events[c['nonce']]) for c in cases]
    print(json.dumps(records, indent=2, ensure_ascii=False))
    return 0 if records and all(r['passed'] and not r['mismatches'] for r in records) else 1


if __name__ == '__main__':
    raise SystemExit(main())
