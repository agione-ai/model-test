import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from render_protocol_contract_report import replace_choice_cases
from run_tool_contract_replay import BASELINES, materialize, selected
from slbench.tool_fixture_provision import SPECS


class ChoiceRetestTest(unittest.TestCase):
    def test_updates_only_choice_cases_and_keeps_new_and_previous_ids(self):
        raw = [r for r in materialize(BASELINES / 'parameters.jsonl', BASELINES / 'sse.json')
               if selected(r, 'tool-choice-modes')]
        self.assertEqual(24, len(raw))
        original = [{**r, 'case': r['scenario'] + '/call', 'requestId': f'previous-{i}', 'status': 'unverified'}
                    for i, r in enumerate(raw)]
        unchanged = {'suite': 'headers', 'status': 'fail'}
        with TemporaryDirectory() as location:
            path = Path(location)
            replay, evidence = [], []
            for i, row in enumerate(raw):
                nonce = f'{i:032x}'
                replay.append({**row, 'nonce': nonce, 'http': 400, 'headers': {'request-id': f'new-{i}'}})
                payload = {**row['sent'], 'model': SPECS[row['protocol']].model}
                evidence.append('TOOL_FIXTURE_EVIDENCE ' + json.dumps({
                    'nonce': nonce, 'mockerCode': SPECS[row['protocol']].code, 'stage': 'call', 'body': payload}))
            (path / 'replay.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in replay), encoding='utf-8')
            (path / 'mock-evidence.log').write_text('\n'.join(evidence), encoding='utf-8')
            updated = replace_choice_cases([*original, unchanged], path)
            self.assertEqual(unchanged, updated[-1])
            self.assertEqual({'pass'}, {r['status'] for r in updated[:-1]})
            self.assertEqual('new-0', updated[0]['requestId'])
            self.assertEqual('previous-0', updated[0]['observations'][0]['actual']['requestId'])
            (path / 'replay.jsonl').write_text('', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'must match all 24'):
                replace_choice_cases(original, path)
