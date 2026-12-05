"""Unit tests for SOP-first interview, clarification, and blueprint review."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml

from awd_builder.core.errors import WorkflowError
from awd_builder.scaffold.interview import (
    collect_interview_answers,
    format_blueprint,
    review_blueprint,
    run_interview,
)
from awd_builder.scaffold.prompts import build_sop_blueprint_prompt


def _sample_sop_plan(open_questions=None):
    return {
        "name": "refund-triage",
        "generator": "claude-code",
        "harnesses": ["claude-code"],
        "sop": {
            "summary": "Triage customer refund requests.",
            "trigger": "Customer submits refund request.",
            "actors": ["Support Specialist", "Finance Approver"],
            "blueprint_approved": False,
            "open_questions": list(open_questions or []),
            "steps": [
                {
                    "id": "verify-eligibility",
                    "title": "Verify Eligibility",
                    "responsibility": "Check 30-day order window.",
                    "inputs": ["order_id"],
                    "outputs": ["eligibility_status"],
                    "rules": ["Orders older than 30 days are ineligible."],
                    "exceptions": ["Missing order_id -> request from customer."],
                    "approvals": [],
                    "agent_required": False,
                    "mapping": {"scripts": ["check-refund-window"]},
                    "rationale": "Deterministic date check.",
                },
                {
                    "id": "approve-payout",
                    "title": "Approve Payout",
                    "responsibility": "Authorize refund disbursement.",
                    "inputs": ["eligibility_status"],
                    "outputs": ["payout_decision"],
                    "approvals": ["Finance Approver must confirm before payout."],
                    "agent_required": True,
                    "mapping": {"agents": ["refund-reviewer"], "gates": ["require-finance-approval"]},
                    "rationale": "Requires judgment and explicit human sign-off.",
                },
            ],
        },
        "agents": [
            {
                "name": "refund-reviewer",
                "description": "Reviews refund edge cases.",
                "sop_steps": ["approve-payout"],
            }
        ],
        "scripts": [
            {
                "name": "check-refund-window",
                "description": "Check 30-day window.",
                "runtime": "python",
                "sop_steps": ["verify-eligibility"],
            }
        ],
        "gates": [
            {
                "name": "require-finance-approval",
                "kind": "approval",
                "applies_to": ["agent/refund-reviewer"],
                "sop_steps": ["approve-payout"],
            }
        ],
    }


class SopInterviewTests(unittest.TestCase):
    def test_collect_answers_reads_sop_file_without_interactive_prompts(self):
        with tempfile.TemporaryDirectory() as tmp:
            sop_path = Path(tmp) / "refund-sop.md"
            sop_path.write_text("When a customer requests a refund, check 30-day window.", encoding="utf-8")
            answers = collect_interview_answers(sop_file=sop_path, target=tmp)
            self.assertIn("30-day window", answers["goal"])
            self.assertEqual(answers["sop_source_file"], "refund-sop.md")

    def test_sop_blueprint_prompt_forbids_inventing_policy(self):
        prompt = build_sop_blueprint_prompt(
            {
                "name": "refund-triage",
                "goal": "Triage customer refunds.",
                "steps": "Check window, approve payout",
                "rules": "None specified",
                "approvals": "Finance Approver",
                "generator": "claude-code",
                "harnesses": ["claude-code"],
            }
        )
        self.assertIn("open_questions", prompt)
        self.assertIn("MUST NOT invent", prompt)
        self.assertIn("rationale", prompt)
        self.assertIn("agents:\n  - name:", prompt)
        self.assertIn("description:", prompt)

    def test_format_blueprint_shows_steps_mappings_and_rationales(self):
        plan = _sample_sop_plan()
        rendered = format_blueprint(plan)
        self.assertIn("verify-eligibility", rendered)
        self.assertIn("Deterministic date check.", rendered)
        self.assertIn("check-refund-window", rendered)
        self.assertIn("Finance Approver must confirm before payout.", rendered)

    def test_review_blueprint_asks_open_questions_before_approval(self):
        plan = _sample_sop_plan(open_questions=["What is the maximum auto-refund amount?"])
        prompts = []
        responses = iter(["$50", "accept"])

        def fake_input(_):
            return next(responses)

        def fake_output(text):
            prompts.append(text)

        reviewed = review_blueprint(plan, input_fn=fake_input, output_fn=fake_output)
        self.assertTrue(reviewed["sop"]["blueprint_approved"])
        self.assertEqual(reviewed["sop"]["open_questions"], [])
        self.assertTrue(any("maximum auto-refund amount" in p for p in prompts))

    def test_review_blueprint_reject_leaves_unapproved(self):
        plan = _sample_sop_plan()
        reviewed = review_blueprint(plan, input_fn=lambda _: "reject", output_fn=lambda _: None)
        self.assertFalse(reviewed["sop"]["blueprint_approved"])

    def test_run_interview_with_sop_file_and_approve_writes_approved_plan(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "sop.md").write_text("Refund SOP text", encoding="utf-8")
            answers = collect_interview_answers(sop_file=root / "sop.md", target=root)
            plan_yaml = yaml.safe_dump(_sample_sop_plan(), sort_keys=False)

            with patch("awd_builder.scaffold.interview.run_agent", return_value=(0, plan_yaml, "")):
                dest = run_interview(root, answers=answers, approve=True)

            self.assertIsNotNone(dest)
            saved = yaml.safe_load(dest.read_text(encoding="utf-8"))
            self.assertTrue(saved["sop"]["blueprint_approved"])
            self.assertFalse((root / ".awd-builder" / "canonical").exists())

    def test_run_interview_rejects_unanswered_open_questions_when_approve_flag_set(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "sop.md").write_text("Refund SOP text", encoding="utf-8")
            answers = collect_interview_answers(sop_file=root / "sop.md", target=root)
            plan_yaml = yaml.safe_dump(_sample_sop_plan(open_questions=["Missing threshold?"]), sort_keys=False)

            with patch("awd_builder.scaffold.interview.run_agent", return_value=(0, plan_yaml, "")):
                with self.assertRaises(WorkflowError):
                    run_interview(root, answers=answers, approve=True)

    def test_run_interview_validates_plan_before_interactive_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "sop.md").write_text("Refund SOP text", encoding="utf-8")
            answers = collect_interview_answers(sop_file=root / "sop.md", target=root)
            bad_plan = _sample_sop_plan()
            bad_plan["agents"] = [{"name": "refund-reviewer"}]
            plan_yaml = yaml.safe_dump(bad_plan, sort_keys=False)

            def fail_if_prompted(_):
                raise AssertionError("review_blueprint should not prompt on invalid plan")

            with patch("awd_builder.scaffold.interview.run_agent", return_value=(0, plan_yaml, "")):
                with self.assertRaises(WorkflowError):
                    run_interview(
                        root,
                        answers=answers,
                        interactive_review=True,
                        input_fn=fail_if_prompted,
                        output_fn=lambda _: None,
                    )


if __name__ == "__main__":
    unittest.main()
