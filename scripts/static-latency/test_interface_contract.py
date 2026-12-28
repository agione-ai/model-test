from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from render_interface_contract_report import aggregate, body_pairs, write_report
from slbench.header_fixture_probe import evaluate, headers_for, probe
from slbench.interface_acceptance import observe_request_shapes
from slbench.interface_profile import HEADER_SCENARIOS, representative
from slbench.interface_full_profile import descriptive_mapping, frozen_matrix, key_of
from slbench.tool_fixture_provision import SPECS


class InterfaceContractTest(unittest.TestCase):
    def test_html_top_contains_only_summary_and_links_to_category_details(self):
        cases = [aggregate(group, 'chat', None, 'one', {'direct': {'status': 'pass'}, 'gateway': {'status': status}})
                 for group, status in (('headers', 'pass'), ('parameters', 'observed'), ('features', 'fail'))]
        report = {'cases': cases, 'profile': 'full', 'acceptancePolicy': 'fixture-policy', 'selectedCapabilities': ['tools'],
                  'reclassified': True, 'startedAt': '2026-12-26T14:46:23Z', 'coverage': {'retained': 155}, 'excluded': ['fixture']}
        with TemporaryDirectory() as work:
            path = Path(work) / 'report.html'
            write_report(path, report)
            page = path.read_text(encoding='utf-8')
        top, details = page.split('<h2 id="headers">', 1)
        self.assertIn('<title>场景 1 · 接口兼容性对照</title>', top)
        self.assertIn('<h1>场景 1 · AGIOne 接口兼容性对照</h1>', top)
        self.assertIn('测试汇总', top)
        for section, class_name in (('headers', 'pass'), ('parameters', 'observed'), ('features', 'fail')):
            self.assertIn(f'href="#{section}"', top)
            self.assertIn(f'<td class="{class_name}">1</td>', top)
        self.assertIn('合计（3）', top)
        self.assertNotIn('coverage.json', top)
        self.assertNotIn('fixture-policy', top)
        self.assertIn('对照证据', details)
        self.assertIn('未重新发包', details)
        self.assertIn('href="coverage.json"', details)
        self.assertNotIn('retained', details)

    def test_text_rejection_current_policy_accepts_only_400_and_public_code(self):
        case = {'protocol': 'chat', 'version': None, 'scenario': 'reject'}
        for side in ('direct', 'gateway'):
            case[side] = {'nonce': side, 'sent': headers_for(side, 'reject', None), 'http': 400, 'sseData': False,
                          'headers': {'content-type': 'application/json'}, 'error': {'code': 'provider_invalid_request'}}
        def contract(current):
            return {a['path']: a['status'] for a in evaluate(case, {}, text_rejection_is_bad_request=current)['assertions']}
        self.assertEqual('fail', contract(False)['gateway/response/http'])
        self.assertEqual('pass', contract(True)['gateway/response/http'])
        self.assertEqual('pass', contract(True)['gateway/response/error/code'])
        case['gateway']['error']['code'] = 'model_unavailable'
        self.assertEqual('fail', contract(True)['gateway/response/error/code'])

    def test_designed_stream_default_is_ignored_only_when_omitted_and_boolean_false(self):
        raw = {'entry': 'gateway', 'http': 200, 'contentType': 'application/json', 'expected': {'stream': '[absent]'}}
        def evaluate_shape(check):
            result = {'status': 'fail', 'checks': [check], 'observations': []}
            observe_request_shapes(raw, result)
            return result
        change = {'path': 'mock/1/stream', 'expected': '[absent]', 'actual': False}
        result = evaluate_shape(change)
        self.assertEqual('pass', result['status'])
        self.assertEqual([], result['observations'])
        for actual in (0, 'false', True, None):
            self.assertEqual('fail', evaluate_shape({**change, 'actual': actual})['status'])
        self.assertEqual('fail', evaluate_shape({**change, 'path': 'mock/1/nested.stream'})['status'])
        for update in ({'entry': 'direct'}, {'expected': {'stream': True}}, {'contentType': 'text/event-stream'}):
            original = {'status': 'fail', 'checks': [change], 'observations': []}
            observe_request_shapes({**raw, **update}, original)
            self.assertEqual('fail', original['status'])
        missing_path = {'path': 'response/error/param', 'expected': 'temperature', 'actual': None}
        mixed = {'status': 'fail', 'checks': [change, missing_path], 'observations': []}
        observe_request_shapes(raw, mixed)
        self.assertEqual('fail', mixed['status'])
        self.assertEqual([missing_path], mixed['checks'])

    def test_nonstandard_null_observation_does_not_mask_response_differences(self):
        raw = {'legacy': True, 'entry': 'gateway', 'http': 200, 'protocol': 'chat', 'sent': {'parallel_tool_calls': None},
               'headers': {'content-type': 'application/json'}}
        omission = {'path': '/parallel_tool_calls', 'expected': None, 'actual': '[absent]'}
        terminal = {'path': 'response', 'expected': 'response.incomplete', 'actual': 'error'}
        item = {'status': 'fail', 'checks': [omission, terminal], 'observations': []}
        observe_request_shapes(raw, item)
        self.assertEqual('fail', item['status'])
        self.assertEqual([terminal], item['checks'])
        self.assertEqual('nonstandard_nullable_input_omitted', item['observations'][0]['rule'])
        for update in ({'entry': 'direct'}, {'protocol': 'responses'}, {'sent': {'parallel_tool_calls': False}}):
            item = {'status': 'fail', 'checks': [omission], 'observations': []}
            observe_request_shapes({**raw, **update}, item)
            self.assertEqual('fail', item['status'])
            self.assertEqual([], item['observations'])
        control = {'direct': {'status': 'pass'}, 'gateway': {'status': 'observed'}}
        self.assertEqual('observed', aggregate('body', 'chat', None, 'one', control)['status'])
        control['direct']['status'] = 'fail'
        self.assertEqual('unverified', aggregate('body', 'chat', None, 'one', control)['status'])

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
