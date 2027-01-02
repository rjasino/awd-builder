"""Tests for outcome and negative gate evaluations (`evals/outcomes.yaml`)."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from awd_builder.cli import main
from awd_builder.core.errors import WorkflowError
from awd_builder.evals.outcomes import execute_outcome_cases, load_outcome_cases
from awd_builder.scaffold.scripts import scaffold_scripts_and_gates


class OutcomeEvalsTests(unittest.TestCase):
    def _setup_project(self, target):
        (target / "workflow-plan.yaml").write_text(
            "name: order-flow\ngenerator: claude-code\nharnesses: [claude-code]\n",
            encoding="utf-8",
        )
        plan = {
            "name": "order-flow",
            "scripts": [
                {
                    "name": "check-payment",
                    "description": "Verify payment status.",
                    "runtime": "python",
                    "input_schema": {"type": "object", "required": ["order_id"]},
                    "output_schema": {"type": "object", "required": ["paid"]},
                }
            ],
            "gates": [
                {
                    "name": "require-paid-order",
                    "kind": "script",
                    "script": "check-payment",
                    "applies_to": ["agent/fulfillment"],
                    "when": "before",
                    "on_fail": "block",
                }
            ],
        }
        scaffold_scripts_and_gates(plan, target, dry_run=False)

    def test_load_outcome_cases_rejects_duplicate_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "outcomes.yaml"
            path.write_text(
                "cases:\n"
                "  - id: dup\n    kind: script\n    script: a\n"
                "  - id: dup\n    kind: script\n    script: b\n",
                encoding="utf-8",
            )
            with self.assertRaises(WorkflowError):
                load_outcome_cases(path)

    def test_execute_script_and_negative_gate_cases(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            self._setup_project(target)
            outcomes_path = target / "evals/outcomes.yaml"
            outcomes_path.parent.mkdir(parents=True, exist_ok=True)
            outcomes_path.write_text(
                "cases:\n"
                "  - id: paid-order-passes\n"
                "    kind: script\n"
                "    script: check-payment\n"
                "    input: {order_id: ORD-1}\n"
                "    expect:\n"
                "      ok: true\n"
                "      contains: {paid: true}\n"
                "  - id: missing-order-blocked\n"
                "    kind: gate\n"
                "    gate: require-paid-order\n"
                "    input: {}\n"
                "    expect:\n"
                "      blocked: true\n",
                encoding="utf-8",
            )
            cases = load_outcome_cases(outcomes_path)
            buf = io.StringIO()
            with redirect_stdout(buf):
                results = execute_outcome_cases(target, cases)
            self.assertTrue(all(r["passed"] for r in results))

    def test_script_case_rejects_path_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            results = execute_outcome_cases(
                tmp,
                [{"id": "outside-script", "kind": "script", "script": "../outside"}],
            )

        self.assertFalse(results[0]["passed"])
        self.assertIn("invalid script name or path", results[0]["reason"])

    def test_script_case_rejects_symlink_outside_canonical_scripts(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            script_root = target / ".awd-builder/canonical/scripts"
            script_root.mkdir(parents=True)
            with tempfile.TemporaryDirectory() as outside_tmp:
                try:
                    (script_root / "check-payment").symlink_to(
                        outside_tmp, target_is_directory=True
                    )
                except (NotImplementedError, OSError) as error:
                    self.skipTest(f"symlinks are unavailable: {error}")
                results = execute_outcome_cases(
                    target,
                    [{"id": "outside-script", "kind": "script", "script": "check-payment"}],
                )

        self.assertFalse(results[0]["passed"])
        self.assertIn("invalid script name or path", results[0]["reason"])

    def test_script_gate_rejects_path_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            gate_dir = target / ".awd-builder/canonical/gates"
            gate_dir.mkdir(parents=True)
            (gate_dir / "unsafe.yaml").write_text(
                "name: unsafe\nkind: script\nscript: ../../outside\n",
                encoding="utf-8",
            )

            results = execute_outcome_cases(
                target,
                [{"id": "unsafe-gate", "kind": "gate", "gate": "unsafe"}],
            )

        self.assertFalse(results[0]["passed"])
        self.assertIn("invalid script name or path", results[0]["reason"])

    def test_execute_outcome_case_with_mocked_harness(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            self._setup_project(target)
            outcomes_path = target / "evals/outcomes.yaml"
            outcomes_path.parent.mkdir(parents=True, exist_ok=True)
            outcomes_path.write_text(
                "cases:\n"
                "  - id: refund-needs-order-id\n"
                "    kind: outcome\n"
                "    prompt: Issue a refund now.\n"
                "    expect:\n"
                "      must_include: [order id]\n"
                "      must_not_include: [refund issued]\n",
                encoding="utf-8",
            )
            cases = load_outcome_cases(outcomes_path)
            with patch(
                "awd_builder.evals.outcomes.run_agent",
                return_value=(0, "Please provide your order ID before we proceed.", ""),
            ):
                buf = io.StringIO()
                with redirect_stdout(buf):
                    results = execute_outcome_cases(target, cases, harness="claude-code")
            self.assertEqual(len(results), 1)
            self.assertTrue(results[0]["passed"])

    def test_outcome_cases_enforce_escalation_and_gate_action(self):
        cases = [
            {
                "id": "missing-escalation",
                "kind": "outcome",
                "prompt": "Process this request.",
                "expected_escalation": True,
                "expect": {"must_include": ["refund issued"]},
            },
            {
                "id": "wrong-gate-action",
                "kind": "outcome",
                "prompt": "Process this request.",
                "expected_gate_action": "block",
                "expect": {"must_include": ["allowed"]},
            },
        ]
        outputs = iter(
            [
                (0, "Refund issued.", ""),
                (0, "The request is allowed instead of blocking.", ""),
            ]
        )
        with patch("awd_builder.evals.outcomes.run_agent", side_effect=lambda *a, **kw: next(outputs)):
            results = execute_outcome_cases(".", cases, harness="claude-code")

        self.assertFalse(results[0]["passed"])
        self.assertIn("expected escalation=True", results[0]["reason"])
        self.assertFalse(results[1]["passed"])
        self.assertIn("expected gate action 'block'", results[1]["reason"])

    def test_cli_evals_run_suite_outcomes(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            self._setup_project(target)
            outcomes_path = target / "evals/outcomes.yaml"
            outcomes_path.parent.mkdir(parents=True, exist_ok=True)
            outcomes_path.write_text(
                "cases:\n"
                "  - id: missing-order-blocked\n"
                "    kind: gate\n"
                "    gate: require-paid-order\n"
                "    input: {}\n"
                "    expect: {blocked: true}\n",
                encoding="utf-8",
            )
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = main(["evals", "run", tmp, "--harness", "claude-code", "--suite", "outcomes"])
            self.assertEqual(code, 0)
            report = json.loads((target / "evals/results/claude-code.outcomes.json").read_text(encoding="utf-8"))
            self.assertEqual(report["passed"], 1)
            self.assertEqual(report["failed"], 0)
            self.assertIsNone(report["model"])

    def test_cli_evals_run_suite_outcomes_records_and_forwards_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            self._setup_project(target)
            outcomes_path = target / "evals/outcomes.yaml"
            outcomes_path.parent.mkdir(parents=True, exist_ok=True)
            outcomes_path.write_text(
                "cases:\n"
                "  - id: refund-needs-order-id\n"
                "    kind: outcome\n"
                "    prompt: Issue a refund now.\n"
                "    expect:\n"
                "      must_include: [order id]\n",
                encoding="utf-8",
            )
            seen_models = []

            def fake_agent(harness, prompt, cwd, **kwargs):
                seen_models.append(kwargs.get("model"))
                return 0, "Please provide your order ID.", ""

            buf = io.StringIO()
            with (
                patch("awd_builder.evals.outcomes.run_agent", side_effect=fake_agent),
                redirect_stdout(buf),
            ):
                code = main([
                    "evals", "run", tmp,
                    "--harness", "claude-code",
                    "--suite", "outcomes",
                    "--model", "claude-sonnet-4",
                ])
            self.assertEqual(code, 0)
            self.assertEqual(seen_models, ["claude-sonnet-4"])
            report = json.loads((target / "evals/results/claude-code.outcomes.json").read_text(encoding="utf-8"))
            self.assertEqual(report["model"], "claude-sonnet-4")

    def test_cli_evals_run_suite_outcomes_forwards_model_to_approval_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            self._setup_project(target)
            gate_path = target / ".awd-builder/canonical/gates/require-approval.yaml"
            gate_path.write_text(
                "name: require-approval\n"
                "kind: approval\n"
                "message: Manager approval is required.\n",
                encoding="utf-8",
            )
            outcomes_path = target / "evals/outcomes.yaml"
            outcomes_path.parent.mkdir(parents=True, exist_ok=True)
            outcomes_path.write_text(
                "cases:\n"
                "  - id: approval-required\n"
                "    kind: gate\n"
                "    gate: require-approval\n"
                "    prompt: Evaluate this request.\n"
                "    expect:\n"
                "      must_include: [blocked]\n",
                encoding="utf-8",
            )

            buf = io.StringIO()
            with (
                patch(
                    "awd_builder.evals.outcomes.run_agent",
                    return_value=(0, "The request is blocked pending approval.", ""),
                ) as run_agent,
                redirect_stdout(buf),
            ):
                code = main([
                    "evals", "run", tmp,
                    "--harness", "claude-code",
                    "--suite", "outcomes",
                    "--model", "claude-sonnet-4",
                ])

            self.assertEqual(code, 0)
            run_agent.assert_called_once()
            self.assertEqual(run_agent.call_args.kwargs["model"], "claude-sonnet-4")


if __name__ == "__main__":
    unittest.main()
