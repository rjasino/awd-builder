"""Tests for domain-agnostic templates and `awd-builder scaffold interview`."""

import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from awd_builder.cli import main
from awd_builder.core.errors import WorkflowError
from awd_builder.plan.loader import load_plan
from awd_builder.scaffold.interview import (
    collect_interview_answers,
    extract_yaml_text,
    run_interview,
)

SAMPLE_GENERATED_YAML = """```yaml
name: order-triage
generator: claude-code
harnesses:
  - claude-code
  - codex
folders:
  - docs
  - orders
agents:
  - name: order-reviewer
    description: Reviews incoming customer orders and checks payment status before fulfillment.
    instructions: |
      Check payment status using the payment-gate skill.
      Ask for human approval before issuing refunds.
skills:
  - name: payment-gate
    description: Verifies whether an order is paid and complete before fulfillment.
    instructions: |
      Confirm payment_status == paid. Block unpaid orders.
commands:
  - name: check-order
    description: Check an order before fulfillment.
    instructions: |
      Review $ARGUMENTS using the payment-gate skill.
```"""


class InterviewTests(unittest.TestCase):
    def test_collect_interview_answers_interactive(self):
        responses = iter([
            "Triage customer orders before shipping",
            "order-triage",
            "Check payment, verify address, summarize",
            "Only paid orders proceed",
            "Refunds over $100",
            "codex",
            "codex, agy",
        ])
        out = io.StringIO()
        answers = collect_interview_answers(
            input_fn=lambda _: next(responses),
            output_fn=lambda msg: out.write(msg + "\n"),
        )
        self.assertEqual(answers["name"], "order-triage")
        self.assertEqual(answers["generator"], "codex")
        self.assertEqual(answers["harnesses"], ["codex", "antigravity"])
        self.assertEqual(answers["rules"], "Only paid orders proceed")

    def test_collect_interview_answers_rejects_unsupported_generator(self):
        with self.assertRaises(WorkflowError):
            collect_interview_answers(goal="Invoice review", generator="unknown-cli")

    def test_extract_yaml_text_strips_code_fence(self):
        extracted = extract_yaml_text(SAMPLE_GENERATED_YAML)
        self.assertTrue(extracted.startswith("name: order-triage"))
        self.assertFalse(extracted.endswith("```"))

    def test_run_interview_dry_run_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            answers = collect_interview_answers(
                name="order-triage",
                goal="Triage incoming orders",
                generator="claude-code",
                harnesses="claude-code",
            )
            buf = io.StringIO()
            with redirect_stdout(buf):
                result = run_interview(target, answers=answers, dry_run=True)
            self.assertIsNone(result)
            self.assertFalse((target / "workflow-plan.yaml").exists())
            self.assertIn("Triage incoming orders", buf.getvalue())

    def test_run_interview_writes_validated_plan(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            answers = collect_interview_answers(
                name="order-triage",
                goal="Triage incoming orders",
                generator="claude-code",
                harnesses="claude-code,codex",
            )
            with patch(
                "awd_builder.scaffold.interview.run_agent",
                return_value=(0, SAMPLE_GENERATED_YAML, ""),
            ):
                dest = run_interview(target, answers=answers)

            self.assertEqual(dest, target / "workflow-plan.yaml")
            plan = load_plan(dest)
            self.assertEqual(plan["name"], "order-triage")
            self.assertEqual(plan["harnesses"], ["claude-code", "codex"])

    def test_sop_interview_requires_generator_sop_mapping(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            sop_file = target / "policy.md"
            sop_file.write_text("Refund policies require review.", encoding="utf-8")
            answers = collect_interview_answers(
                sop_file=sop_file,
                target=target,
                generator="claude-code",
            )
            with patch(
                "awd_builder.scaffold.interview.run_agent",
                return_value=(0, SAMPLE_GENERATED_YAML, ""),
            ):
                with self.assertRaisesRegex(WorkflowError, "must include an 'sop' mapping"):
                    run_interview(target, answers=answers)

    def test_run_interview_refuses_overwrite_without_force(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            (target / "workflow-plan.yaml").write_text("name: existing\n", encoding="utf-8")
            answers = collect_interview_answers(goal="Anything", generator="claude-code")
            with self.assertRaises(WorkflowError):
                run_interview(target, answers=answers, force=False)

    def test_cli_scaffold_init_with_template_preset(self):
        with tempfile.TemporaryDirectory() as tmp:
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = main(["scaffold", "init", tmp, "--template", "operations"])
            self.assertEqual(code, 0)
            plan = load_plan(Path(tmp) / "workflow-plan.yaml")
            self.assertEqual(plan["name"], "ops-workflow")


if __name__ == "__main__":
    unittest.main()
