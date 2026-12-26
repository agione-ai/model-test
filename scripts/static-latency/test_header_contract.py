import unittest
import json

from slbench.header_fixture_probe import evaluate, headers_for, parse_evidence
from slbench.tool_sse_contract import check_stream


class HeaderContractTest(unittest.TestCase):
    def build_case(self):
        def side(nonce):
            return {'nonce': nonce, 'sent': headers_for(nonce, 'sse', None), 'sseData': True,
                    'truncated': False, 'http': 200,
                    'headers': {'cache-control': 'no-cache, no-store, max-age=0, must-revalidate',
                                'content-type': 'text/event-stream', 'x-request-id': 'req-1'}}
        return {'protocol': 'chat', 'version': None, 'scenario': 'sse', 'direct': side('a'*32), 'gateway': side('b'*32)}

    def test_missing_trace_is_unverified_and_normalized_cache_passes(self):
        result = evaluate(self.build_case(), {})
        check = {row['path']: row for row in result['assertions']}
        self.assertEqual('unverified', check['gateway/mockReceipts']['status'])
        self.assertEqual('pass', check['gateway/response/cache-control']['status'])
        self.assertNotIn('gateway/mock/1/custom', check)

    def test_every_retry_is_checked_and_unrelated_logs_ignored(self):
        case = self.build_case()
        nonce = case['gateway']['nonce']
        a = {'nonce': nonce, 'mockerCode': '93001', 'scenario': 'sse', 'unexpectedCredentialPresent': False}
        b = {**a, 'unexpectedCredentialPresent': True}
        c = {**a, 'nonce': 'not-from-this-run'}
        lines = ['HEADER_FIXTURE_EVIDENCE ' + json.dumps(row) for row in (a, b, c)]
        result = evaluate(case, parse_evidence(lines, {nonce}))
        check = {row['path']: row for row in result['assertions']}
        self.assertEqual(2, check['gateway/mockReceipts']['actual'])
        self.assertEqual('pass', check['gateway/mock/1/unexpectedCredentialPresent']['status'])
        self.assertEqual('fail', check['gateway/mock/2/unexpectedCredentialPresent']['status'])

    def test_responses_done_sentinel_does_not_invalidate_sequence(self):
        nonce = 'b'*32
        call = {'type': 'function_call', 'name': 'contract_lookup', 'call_id': 'call_fixture_' + nonce,
                'arguments': json.dumps({'nonce': nonce})}
        frames = [{'type': 'response.output_item.done', 'sequence_number': 0, 'output_index': 0, 'item': call},
                  {'type': 'response.completed', 'sequence_number': 1, 'response': {'output': [call]}},
                  {'type': '[DONE]'}]
        self.assertTrue(all(check_stream('responses', 'call', nonce, frames).values()))
        frames[1]['sequence_number'] = 0
        self.assertFalse(check_stream('responses', 'call', nonce, frames)['sequence'])
