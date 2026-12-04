"""Tests for SOP-linked outcome evaluation cases and coverage reporting."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml

from awd_builder.core.errors import WorkflowError
from awd_builder.evals.outcomes import (
    execute_outcome_cases,
    load_outcome_cases,
    save_outcome_report,
)
from awd_builder.evals.report import summarize_outcome_sop_coverage


class SopOutcomesTests(unittest.TestCase):
    def test_validates_case_type_and_expected_gate_action(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "outcomes.yaml"
            path.write_text(
                yaml.safe_dump(
                    {
                        "cases": [
                            {
                                "id": "bad-type",
                                "kind": "outcome",
                                "prompt": "Test",
                                "case_type": "invalid",
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaises(WorkflowError):
                load_outcome_cases(path)

            path.write_text(
                yaml.safe_dump(
                    {
                        "cases": [
                            {
                                "id": "bad-gate",
                                "kind": "outcome",
                                "prompt": "Test",
                                "expected_gate_action": "ignore",
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaises(WorkflowError):
                load_outcome_cases(path)

    def test_executes_normal_edge_negative_cases_and_reports_sop_coverage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "outcomes.yaml"
            path.write_text(
                yaml.safe_dump(
                    {
                        "cases": [
                            {
                                "id": "normal-refund",
                                "kind": "outcome",
                                "case_type": "normal",
                                "sop_step": "verify-eligibility",
                                "prompt": "Order 123, 5 days old.",
                                "expect": {"must_include": ["eligible"]},
                            },
                            {
                                "id": "negative-missing-id",
                                "kind": "outcome",
                                "case_type": "negative",
                                "sop_step": "verify-eligibility",
                                "expected_escalation": True,
                                "expected_gate_action": "block",
                                "prompt": "Refund without order ID.",
                                "expect": {"must_include": ["order id"]},
                            },
                        ]
                    }
                ),
                encoding="utf-8",
            )
            cases = load_outcome_cases(path)
            outputs = iter([
                (0, "Order 123 is eligible for refund.", ""),
                (0, "Blocked: missing order ID. Escalating to requester.", ""),
            ])
            with patch("awd_builder.evals.outcomes.run_agent", side_effect=lambda *a, **kw: next(outputs)):
                results = execute_outcome_cases(root, cases, harness="claude-code")

            self.assertEqual(len(results), 2)
            self.assertTrue(all(r["passed"] for r in results))
            self.assertEqual(results[0]["sop_step"], "verify-eligibility")
            self.assertEqual(results[1]["case_type"], "negative")

            report_path = save_outcome_report(root / "evals" / "outcome-results.json", results)
            report_data = json.loads(report_path.read_text(encoding="utf-8"))
            self.assertIn("sop_coverage", report_data)

            summary = summarize_outcome_sop_coverage(results)
            self.assertEqual(summary["by_case_type"]["normal"]["passed"], 1)
            self.assertEqual(summary["by_case_type"]["negative"]["passed"], 1)
            self.assertEqual(summary["by_sop_step"]["verify-eligibility"]["total"], 2)


if __name__ == "__main__":
    unittest.main()
