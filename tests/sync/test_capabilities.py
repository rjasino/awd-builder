"""Unit tests for data-driven harness capability profiles and reporting."""

import unittest

from awd_builder.core.constants import CAPABILITY_LEVELS, HARNESS_CAPABILITIES, WORKFLOW_HARNESS_NAMES
from awd_builder.sync.capabilities import evaluate_harness_capabilities, format_capability_report


class HarnessCapabilitiesTests(unittest.TestCase):
    def test_all_workflow_harnesses_have_valid_capability_profiles(self):
        self.assertEqual(set(HARNESS_CAPABILITIES.keys()), set(WORKFLOW_HARNESS_NAMES))
        for harness, profile in HARNESS_CAPABILITIES.items():
            with self.subTest(harness=harness):
                for key in ("agents", "skills", "commands", "script_gates", "approval_gates"):
                    self.assertIn(profile[key], CAPABILITY_LEVELS)
                self.assertTrue(profile.get("notes"))

    def test_capability_report_distinguishes_native_and_prompt_only_approvals(self):
        plan = {
            "agents": [{"name": "triage", "description": "Triage"}],
            "gates": [
                {
                    "name": "require-approval",
                    "kind": "approval",
                    "applies_to": ["agent/triage"],
                }
            ],
        }
        findings = evaluate_harness_capabilities(["claude-code", "codex"], plan=plan)
        by_harness = {entry["harness"]: entry for entry in findings}
        self.assertEqual(by_harness["claude-code"]["controls"]["approval_gates"], "native")
        self.assertEqual(by_harness["codex"]["controls"]["approval_gates"], "instruction")

        report = format_capability_report(["claude-code", "codex"], plan=plan)
        self.assertIn("codex", report)
        self.assertIn("instruction (prompt-only)", report)
        self.assertNotIn("codex: approval_gates=enforced", report)


if __name__ == "__main__":
    unittest.main()
