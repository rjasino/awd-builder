"""Tests for domain-agnostic templates and `awd-builder scaffold interview`."""

import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from awd_builder.cli import main
from awd_builder.core.errors import WorkflowError
from awd_builder.plan.loader import load_blueprint, load_plan
from awd_builder.scaffold.interview import (
    _ask,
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
sop:
  summary: Triage customer orders before fulfillment.
  trigger: Customer places an order.
  actors:
    - Order Reviewer
  blueprint_approved: false
  open_questions: []
  steps:
    - id: check-payment
      title: Check Payment
      responsibility: Verify payment status before fulfillment.
      rules:
        - Only paid orders proceed.
      approvals:
        - Human approval required before issuing refunds.
      agent_required: false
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

    def test_extract_yaml_text_strips_surrounding_prose(self):
        raw = (
            "Here is the updated blueprint.\n\n"
            "Please review the plan and confirm:\n"
            "```yaml\n"
            "name: order-triage\n"
            "generator: antigravity\n"
            "```\n\n"
            "Let me know if you want changes."
        )
        extracted = extract_yaml_text(raw)
        self.assertEqual(extracted, "name: order-triage\ngenerator: antigravity")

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

    def test_run_interview_writes_validated_blueprint(self):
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

            self.assertEqual(dest, target / "blueprint.yaml")
            bp = load_blueprint(dest)
            self.assertEqual(bp["name"], "order-triage")
            self.assertEqual(bp["harnesses"], ["claude-code", "codex"])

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
                return_value=(0, "name: policy-flow\ngenerator: claude-code\nharnesses:\n  - claude-code\n", ""),
            ):
                with self.assertRaisesRegex(WorkflowError, "must include an 'sop' mapping"):
                    run_interview(target, answers=answers)

    def test_run_interview_refuses_overwrite_without_force(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            (target / "blueprint.yaml").write_text("name: existing\n", encoding="utf-8")
            answers = collect_interview_answers(goal="Anything", generator="claude-code")
            with self.assertRaises(WorkflowError):
                run_interview(target, answers=answers, force=False)

    def test_collect_interview_answers_interactive_labels_and_inline_prompt(self):
        responses = iter([
            "Triage customer orders before shipping",
            "",
            "",
            "",
            "",
            "",
            "",
        ])
        out = io.StringIO()
        seen_prompts = []

        def fake_input(prompt):
            seen_prompts.append(prompt)
            return next(responses)

        answers = collect_interview_answers(
            input_fn=fake_input,
            output_fn=lambda msg: out.write(msg + "\n"),
        )
        rendered = out.getvalue()
        self.assertEqual(answers["name"], "triage-customer-orders-before-shipping")
        self.assertIn("Workflow Interview", rendered)
        self.assertIn("[1/7] Workflow Goal", rendered)
        self.assertIn("[7/7] Target Harnesses", rendered)
        self.assertNotIn("\033[", rendered)
        self.assertEqual(seen_prompts[0], "Answer (required): ")
        self.assertTrue(seen_prompts[1].startswith("Answer [default: "))

    def test_ask_emits_and_resets_ansi_colors_when_enabled(self):
        out = io.StringIO()
        seen_prompts = []

        def fake_input(prompt):
            seen_prompts.append(prompt)
            return "codex"

        result = _ask(
            "Which generator CLI?",
            "claude-code",
            label="[6/7] Generator CLI",
            hint="Options: claude-code, codex",
            input_fn=fake_input,
            output_fn=lambda msg: out.write(msg + "\n"),
            use_color=True,
        )
        self.assertEqual(result, "codex")
        rendered = out.getvalue()
        self.assertIn("\033[1m\033[36m[6/7] Generator CLI\033[0m", rendered)
        self.assertIn("\033[2mOptions: claude-code, codex\033[0m", rendered)
        self.assertIn("\033[1m\033[32mAnswer\033[0m", seen_prompts[0])
        self.assertTrue(seen_prompts[0].endswith("\033[0m"))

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
