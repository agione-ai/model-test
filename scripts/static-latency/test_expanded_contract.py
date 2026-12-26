import json
import unittest

from render_expanded_contract_report import analyze
from slbench.expanded_cases import parameter_cases
from slbench.expanded_publication import INPUT, publication_drift
from slbench.expanded_tool_stream import tool_stream_payload
from slbench.tool_fixture_provision import SPECS


class ExpandedContractTest(unittest.TestCase):
    def test_new_messages_does_not_pose_removed_sampling_fields_as_positives(self):
        names = {name for name, *_ in parameter_cases('messages', '2026-10-21')}
        self.assertFalse(names & {'sampling', 'top_k'})
        self.assertIn('stop_sequences', names)

    def test_missing_evidence_is_not_a_passing_or_missing_parameter_result(self):
        row = {'protocol': 'responses', 'case': 'negative', 'scenario': 'expand-params', 'nonce': 'one',
               'entry': 'gateway', 'http': 400, 'clientCheck': True, 'expectedErrorPath': 'top_p'}
        self.assertEqual('unverified', analyze(row, {})['status'])
        logs = {'one': [{'scenario': 'expand-params', 'code': '93002', 'errorParam': 'top_p'}]}
        self.assertEqual('pass', analyze(row, logs)['status'])
        logs['one'].append({'scenario': 'expand-params', 'code': '93002'})
        self.assertEqual('fail', analyze(row, logs)['status'])

    def test_publication_rejects_route_and_config_drift(self):
        spec = SPECS['chat']
        fields = {k: 'one' for k in ('platformModelId', 'modelSourceId', 'endpointId', 'credentialEndpointBindingId', 'providerModelId', 'metaModelId')}
        body = {**fields, 'isPublic': 0, 'apiBase': 'http://10.0.0.1:8081/mocker/93001'}
        detail = {**body, 'routingMode': 'DIRECT', 'protocols': [
            {'protocolId': spec.agione_protocol_id, 'endpoint': spec.agione_endpoint_path, 'inputConfig': INPUT}]}
        self.assertEqual([], publication_drift(detail, spec, body))
        detail['protocols'][0]['inputConfig'] = []
        detail['isPublic'] = 1
        self.assertEqual(['isPublic', 'protocols.inputConfig'], publication_drift(detail, spec, body))

    def test_streamed_chat_tools_join_by_index_and_require_terminal(self):
        def frame(delta, end=None):
            return json.dumps({'choices': [{'delta': delta, 'finish_reason': end}]})
        a = {'index': 0, 'id': 'call-a', 'function': {'name': 'a', 'arguments': '{"key":'}}
        b = {'index': 1, 'id': 'call-b', 'function': {'name': 'b', 'arguments': '{}'}}
        c = {'index': 0, 'function': {'arguments': '"a"}'}}
        pieces = [frame({'tool_calls': [a]}), frame({'tool_calls': [b, c]}), frame({}, 'tool_calls')]
        raw = '\n\n'.join('data: ' + x for x in [*pieces, '[DONE]']).encode()
        choices = tool_stream_payload('chat', raw)['choices']
        first, second = choices[0]['message']['tool_calls']
        self.assertEqual({'key': 'a'}, json.loads(first['function']['arguments']))
        self.assertEqual('call-b', second['id'])
        self.assertEqual({}, tool_stream_payload('chat', raw[:-6]))
