import json
import unittest

from slbench.closure_cases import reasoning_cases
from slbench.closure_draft import DRAFT_INPUT
from slbench.closure_wire import analyze_wire
from slbench.expanded_publication import INPUT


class ClosureContractTest(unittest.TestCase):
    def test_messages_profiles_keep_manual_budget_version_specific(self):
        _, old, _, _, legacy_disabled = reasoning_cases('messages', '2023-06-01')
        _, new, _, _, _ = reasoning_cases('messages', '2026-10-21')
        self.assertEqual(1024, old['thinking']['budget_tokens'])
        self.assertEqual({'type': 'adaptive'}, new['thinking'])
        self.assertEqual('[absent]', legacy_disabled['thinking.budget_tokens'])

    def test_response_incomplete_is_not_completed(self):
        raw = json.dumps({'status': 'incomplete', 'incomplete_details': {'reason': 'max_output_tokens'}}).encode()
        ok, _ = analyze_wire('responses', 'expand-terminal-cut', 'n', raw, False)
        self.assertTrue(ok)
        ok, _ = analyze_wire('responses', 'expand-terminal-refusal', 'n', raw, False)
        self.assertFalse(ok)

    def test_sse_responses_requires_terminal_event(self):
        wire = b'data: {"type":"response.created","response":{"status":"incomplete"}}\n\n'
        self.assertFalse(analyze_wire('responses', 'expand-terminal-cut', 'n', wire, True)[0])
        wire += b'data: {"type":"response.incomplete","response":{"status":"incomplete","incomplete_details":{"reason":"max_output_tokens"}}}\n\n'
        self.assertTrue(analyze_wire('responses', 'expand-terminal-cut', 'n', wire, True)[0])

    def test_draft_does_not_mutate_current_mapping(self):
        self.assertEqual('top_p', INPUT[1]['apiCode'])
        self.assertEqual('temperature', DRAFT_INPUT[1]['apiCode'])
