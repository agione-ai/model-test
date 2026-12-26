import unittest

from compare_feature_contract_evidence import cache_policy_verdict, compare
from run_feature_contract import cache_binding
from slbench.config import BenchBlocked
from slbench.tool_fixture_provision import SPECS


class CachePolicyEvidenceTest(unittest.TestCase):
    def setUp(self):
        self.case = {'protocol': 'responses', 'scenario': 'cache', 'case': 'cold', 'expectedSuccess': True,
                     'cachePolicyCase': 'default_passthrough', 'sentCacheKeySha256': 'key-hash',
                     'sentPrefixSha256': 'prefix-hash', 'passed': True}
        self.seen = {'cacheConfigurationPresent': True, 'cacheConfigurationMatched': True,
                     'cacheKeySha256': 'key-hash', 'prefixContainerMatched': True, 'prefixSha256': 'prefix-hash',
                     'simulatedCacheHit': False}

    def test_default_passthrough_is_required(self):
        matching = {'accepted': True, 'scenario': 'cache', 'observed': self.seen}
        self.assertEqual(cache_policy_verdict(self.case, matching), ('default_passthrough_pass', False))
        self.assertEqual(compare(self.case, [matching])['mismatches'], [])
        lost = {'accepted': False, 'scenario': 'cache', 'errorParam': 'prompt_cache_key',
                'observed': {**self.seen, 'cacheConfigurationPresent': False}}
        compared = compare(self.case, [lost])
        self.assertEqual(compared['cachePolicyVerdict'], 'key_missing_at_upstream')
        self.assertFalse(compared['fallbackTriggerObserved'])
        self.assertTrue(compared['mismatches'])
        self.assertEqual(cache_policy_verdict(self.case, None), ('unverified', False))

    def test_configured_pass_does_not_count_as_default(self):
        matching = {'accepted': True, 'scenario': 'cache', 'observed': self.seen}
        reference = {**self.case, 'cachePolicyCase': 'configured_reference'}
        self.assertEqual(cache_policy_verdict(reference, matching), ('configured_reference_pass', False))
        changed = {**matching, 'observed': {**self.seen, 'cacheKeySha256': 'different'}}
        self.assertEqual(cache_policy_verdict(reference, changed), ('key_changed_before_upstream', False))

    def test_rejection_must_be_explicit_and_after_exact_passthrough(self):
        case = {**self.case, 'scenario': 'cache-reject-key', 'expectedSuccess': False,
                'cachePolicyCase': 'simulated_upstream_rejection'}
        wrong_cause = {'accepted': False, 'scenario': 'cache-reject-key', 'errorParam': 'input',
                       'observed': {**self.seen, 'syntheticKeyRejection': True}}
        self.assertEqual(cache_policy_verdict(case, wrong_cause), ('key_forwarded_but_case_not_confirmed', False))
        rejected = {**wrong_cause, 'errorParam': 'prompt_cache_key'}
        r = compare(case, [rejected])
        self.assertEqual(r['mismatches'], [])
        self.assertEqual(r['cachePolicyVerdict'], 'confirmed_synthetic_upstream_rejection')
        self.assertTrue(r['fallbackTriggerObserved'])

    def test_compared_routes_must_have_the_expected_declaration(self):
        spec = SPECS['chat']
        protocol = {'protocolId': spec.agione_protocol_id, 'endpoint': spec.agione_endpoint_path}
        detail = {'isPublic': 0, 'endpointId': '123', 'credentialEndpointBindingId': '456', 'protocols': [protocol]}
        self.assertEqual(cache_binding(detail, spec, 'default', False), ('123', '456'))
        with self.assertRaises(BenchBlocked):
            cache_binding(detail, spec, 'reference', True)
        protocol['inputConfig'] = '[{"code":"prompt_cache_key","apiCode":"prompt_cache_key"}]'
        self.assertEqual(cache_binding(detail, spec, 'reference', True), ('123', '456'))
        with self.assertRaises(BenchBlocked):
            cache_binding(detail, spec, 'default', False)


if __name__ == '__main__':
    unittest.main()
