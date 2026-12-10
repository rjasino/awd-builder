"""Tests for optional SOP and step-provenance validation in workflow-plan.yaml."""

import unittest

from awd_builder.core.errors import WorkflowError
from awd_builder.plan.exclusions import component_sop_steps, workflow_sop
from awd_builder.plan.validation import validate_blueprint, validate_plan


def _base_plan():
    return {
        "name": "refund-triage",
        "generator": "claude-code",
        "harnesses": ["claude-code"],
        "agents": [],
        "skills": [],
        "commands": [],
    }


def _valid_sop():
    return {
        "summary": "Triage incoming customer refund requests against policy.",
        "trigger": "Customer submits a refund request.",
        "actors": ["Support Specialist", "Finance Approver"],
        "source_file": "docs/refund-sop.md",
        "blueprint_approved": True,
        "open_questions": [],
        "steps": [
            {
                "id": "verify-eligibility",
                "title": "Verify Refund Eligibility",
                "responsibility": "Check order age and payment status.",
                "inputs": ["order_id"],
                "outputs": ["eligibility_status"],
                "rules": ["Orders older than 30 days are ineligible."],
                "exceptions": ["Missing order_id -> request from customer."],
                "approvals": [],
                "agent_required": False,
                "mapping": {
                    "scripts": ["check-refund-window"],
                    "gates": ["require-eligible-order"],
                },
                "rationale": "Fixed 30-day rule is deterministic.",
            }
        ],
    }


class SopValidationTests(unittest.TestCase):
    def test_validate_blueprint_requires_sop_and_forbids_components(self):
        bp = {
            "name": "refund-triage",
            "generator": "claude-code",
            "harnesses": ["claude-code"],
            "sop": {
                "summary": "Triage incoming customer refund requests against policy.",
                "trigger": "Customer submits a refund request.",
                "actors": ["Support Specialist"],
                "blueprint_approved": True,
                "open_questions": [],
                "clarifications": [
                    {"question": "Refund window?", "answer": "30 days"}
                ],
                "steps": [
                    {
                        "id": "verify-eligibility",
                        "title": "Verify Eligibility",
                        "responsibility": "Check order age.",
                    }
                ],
            },
        }
        validate_blueprint(bp)

        no_sop = {
            "name": "refund-triage",
            "generator": "claude-code",
            "harnesses": ["claude-code"],
        }
        with self.assertRaises(WorkflowError):
            validate_blueprint(no_sop)

        for forbidden_key in ("agents", "skills", "commands", "scripts", "gates"):
            with self.subTest(forbidden=forbidden_key):
                bad_bp = dict(bp)
                bad_bp[forbidden_key] = []
                with self.assertRaises(WorkflowError):
                    validate_blueprint(bad_bp)
                bad_bp[forbidden_key] = None
                with self.assertRaises(WorkflowError):
                    validate_blueprint(bad_bp)

        bad_step_bp = {
            **bp,
            "sop": {
                **bp["sop"],
                "steps": [
                    {
                        "id": "verify-eligibility",
                        "title": "Verify Eligibility",
                        "responsibility": "Check order age.",
                        "mapping": {"scripts": ["check-refund-window"]},
                    }
                ],
            },
        }
        with self.assertRaises(WorkflowError):
            validate_blueprint(bad_step_bp)

    def test_validate_plan_accepts_blueprint_provenance_and_clarifications(self):
        plan = _base_plan()
        plan["blueprint"] = "blueprint.yaml"
        plan["agents"] = [
            {
                "name": "refund-reviewer",
                "description": "Reviews refunds.",
                "sop_steps": ["verify-eligibility"],
            }
        ]
        validate_plan(plan)

    def test_legacy_component_only_plan_remains_valid(self):
        plan = _base_plan()
        validate_plan(plan)
        self.assertIsNone(workflow_sop(plan))

    def test_valid_sop_plan_and_provenance_pass(self):
        plan = _base_plan()
        plan["sop"] = _valid_sop()
        plan["scripts"] = [
            {
                "name": "check-refund-window",
                "description": "Check 30-day window.",
                "runtime": "python",
                "sop_steps": ["verify-eligibility"],
            }
        ]
        plan["gates"] = [
            {
                "name": "require-eligible-order",
                "kind": "script",
                "script": "check-refund-window",
                "applies_to": ["command/process-refund"],
                "sop_steps": ["verify-eligibility"],
            }
        ]
        validate_plan(plan)
        sop = workflow_sop(plan)
        self.assertIsNotNone(sop)
        self.assertEqual(sop["steps"][0]["id"], "verify-eligibility")
        self.assertEqual(component_sop_steps(plan["scripts"][0]), ("verify-eligibility",))

    def test_sop_requires_summary_trigger_and_non_empty_steps(self):
        for missing_key in ("summary", "trigger", "steps"):
            with self.subTest(missing=missing_key):
                plan = _base_plan()
                plan["sop"] = _valid_sop()
                del plan["sop"][missing_key]
                with self.assertRaises(WorkflowError):
                    validate_plan(plan)

        plan = _base_plan()
        plan["sop"] = _valid_sop()
        plan["sop"]["steps"] = []
        with self.assertRaises(WorkflowError):
            validate_plan(plan)

    def test_sop_step_id_must_be_unique_kebab_case(self):
        plan = _base_plan()
        plan["sop"] = _valid_sop()
        plan["sop"]["steps"][0]["id"] = "Verify Eligibility"
        with self.assertRaises(WorkflowError):
            validate_plan(plan)

        plan = _base_plan()
        plan["sop"] = _valid_sop()
        plan["sop"]["steps"].append(dict(plan["sop"]["steps"][0]))
        with self.assertRaises(WorkflowError):
            validate_plan(plan)

    def test_sop_source_file_must_be_safe_relative_path(self):
        for bad_path in ("../secret.md", "/etc/passwd", "C:\\sop.md"):
            with self.subTest(bad_path=bad_path):
                plan = _base_plan()
                plan["sop"] = _valid_sop()
                plan["sop"]["source_file"] = bad_path
                with self.assertRaises(WorkflowError):
                    validate_plan(plan)

    def test_approved_blueprint_cannot_have_open_questions(self):
        plan = _base_plan()
        plan["sop"] = _valid_sop()
        plan["sop"]["open_questions"] = ["What is the refund cap?"]
        plan["sop"]["blueprint_approved"] = True
        with self.assertRaises(WorkflowError):
            validate_plan(plan)

    def test_component_sop_steps_must_reference_known_step_ids(self):
        plan = _base_plan()
        plan["sop"] = _valid_sop()
        plan["agents"] = [
            {
                "name": "triage",
                "description": "Triage requests.",
                "sop_steps": ["non-existent-step"],
            }
        ]
        with self.assertRaises(WorkflowError):
            validate_plan(plan)


if __name__ == "__main__":
    unittest.main()
