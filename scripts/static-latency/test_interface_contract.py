import unittest
from unittest.mock import patch

from render_interface_contract_report import aggregate, body_pairs
from slbench.header_fixture_probe import probe
from slbench.interface_profile import HEADER_SCENARIOS, representative
from slbench.interface_full_profile import descriptive_mapping, frozen_matrix, key_of
from slbench.tool_fixture_provision import SPECS


class InterfaceContractTest(unittest.TestCase):
    def test_full_profile_maps_every_old_record_without_sending_store(self):
        cases, mapping = frozen_matrix()
        combined = [*mapping, *descriptive_mapping()]
        self.assertEqual(243, len(combined))
        self.assertEqual(43, sum(row['disposition'] == 'excluded' for row in combined))
        self.assertTrue(any(row['disposition'] == 'merged' for row in mapping))
        self.assertEqual(len(cases), len({key_of(row) for row in cases}))
        self.assertTrue(all(not ({'store', 'prompt_cache_key'} & row['sent'].keys()) for row in cases))
        self.assertIn('parameter', {row['scenario'] for row in cases if row['negative'] and row['suite'] == 'sse'})

    def test_core_does_not_execute_optional_or_management_cases(self):
        targets = {slug: {'model': slug} for slug in SPECS}
        seen = []
        def stub(client, slug, version, case, nonce, side, origin, key):
            seen.append(case)
            return {'case': case.name}, {}
        with patch('slbench.interface_profile.call', side_effect=stub):
            rows = list(representative(None, 'http://mock', 'key', targets, ()))
        self.assertEqual({'body', 'terminal'}, {r['suite'] for r in rows})
        self.assertEqual(34, len(rows))
        self.assertEqual(8, sum(c.name == 'stream_omitted' and 'stream' not in c.body for c in seen))
        self.assertTrue(all(not ({'store', 'background', 'conversation', 'prompt_cache_key'} & c.body.keys()) for c in seen))

    def test_gateway_failure_is_difference_only_with_valid_direct_control(self):
        self.assertEqual('fail', aggregate('body', 'chat', None, 'one', {'direct': {'status': 'pass'}, 'gateway': {'status': 'fail'}})['status'])
        for direct in (None, {'status': 'fail'}, {'status': 'unverified'}):
            self.assertEqual('unverified', aggregate('body', 'chat', None, 'one', {'direct': direct, 'gateway': {'status': 'fail'}})['status'])

    def test_report_rejects_json_success_with_event_stream_header(self):
        raw = {'case': 'json', 'suite': 'body', 'scenario': 'expand-params', 'protocol': 'chat', 'entry': 'gateway',
               'nonce': 'g', 'http': 200, 'contentType': 'text/event-stream', 'expectedContentType': 'application/json',
               'clientCheck': True, 'expected': {}}
        other = {**raw, 'nonce': 'd', 'entry': 'direct', 'contentType': 'application/json'}
        logs = {r['nonce']: [{'scenario': 'expand-params', 'code': '93001', 'observed': {}}] for r in (raw, other)}
        result, = body_pairs([raw, other], logs)
        self.assertEqual('fail', result['status'])
        self.assertEqual('response/content-type', result['gateway']['checks'][0]['path'])

    def test_selected_header_scenarios_only(self):
        client = type('Client', (), {'model_key': 'test-client', 'inference_url': staticmethod(lambda target: target),
                                     'inference_headers': staticmethod(lambda _: {})})()
        with patch('slbench.header_fixture_probe.invoke', return_value={'http': 200, 'headers': {}}) as wire:
            cases = probe(client, {k: {'model': k} for k in SPECS}, 'http://mock', 'test-mock', scenarios=HEADER_SCENARIOS)
        self.assertEqual(20, len(cases))
        self.assertEqual(40, wire.call_count)
        self.assertNotIn('fault', {r['scenario'] for r in cases})
