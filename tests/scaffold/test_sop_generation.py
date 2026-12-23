"""Integration tests for SOP blueprint-gated generation and manual plan coexistence."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml

from awd_builder.core.constants import CANONICAL_MANIFEST
from awd_builder.core.errors import WorkflowError
from awd_builder.scaffold.blueprint_init import synthesize_workflow_plan
from awd_builder.scaffold.manifest import load_canonical_manifest
from awd_builder.scaffold.prompts import build_workflow_plan_from_blueprint_prompt
from awd_builder.scaffold.workflow import scaffold


def _approved_sop_plan():
    return {
        "name": "refund-triage",
        "generator": "claude-code",
        "harnesses": ["claude-code"],
        "external_skills": [],
        "sop": {
            "summary": "Triage customer refunds.",
            "trigger": "Customer submits refund request.",
            "blueprint_approved": True,
            "open_questions": [],
            "steps": [
                {
                    "id": "verify-eligibility",
                    "title": "Verify Eligibility",
                    "responsibility": "Check 30-day window.",
                    "agent_required": False,
                    "mapping": {"scripts": ["check-refund-window"]},
                },
                {
                    "id": "review-exception",
                    "title": "Review Exception",
                    "responsibility": "Assess edge case.",
                    "agent_required": True,
                    "mapping": {"agents": ["refund-reviewer"]},
                },
            ],
        },
        "agents": [
            {
                "name": "refund-reviewer",
                "description": "Reviews refund exceptions.",
                "sop_steps": ["review-exception"],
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
    }


class SopGenerationTests(unittest.TestCase):
    def test_unapproved_sop_blueprint_blocks_generation(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan = _approved_sop_plan()
            plan["sop"]["blueprint_approved"] = False
            with self.assertRaises(WorkflowError):
                scaffold(plan, Path(tmp), dry_run=False)

    def test_approved_sop_records_manifest_provenance_and_skips_agentless(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plan = _approved_sop_plan()

            def fake_run_agent(_gen, _prompt, cwd, **_kwargs):
                agent_file = Path(cwd) / ".awd-builder" / "canonical" / "agents" / "refund-reviewer.md"
                agent_file.parent.mkdir(parents=True, exist_ok=True)
                agent_file.write_text("---\nname: refund-reviewer\ndescription: Reviews\n---\nBody\n", encoding="utf-8")
                return 0, "", ""

            with patch("awd_builder.scaffold.workflow.run_agent", side_effect=fake_run_agent):
                scaffold(plan, root, dry_run=False)

            self.assertTrue((root / CANONICAL_MANIFEST).is_file())
            manifest = load_canonical_manifest(root)
            agent_rel = ".awd-builder/canonical/agents/refund-reviewer.md"
            self.assertIn(agent_rel, manifest["files"])
            self.assertEqual(manifest["files"][agent_rel]["sop_steps"], ["review-exception"])
            self.assertEqual(manifest["files"][agent_rel]["origin"], "generated")
            # Only 1 agent generated (agentless step did not create an extra agent)
            agents_dir = root / ".awd-builder" / "canonical" / "agents"
            self.assertEqual([p.name for p in agents_dir.glob("*.md")], ["refund-reviewer.md"])

    def test_customized_canonical_file_is_protected_with_diff_on_resaffold(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plan = _approved_sop_plan()
            agent_rel = ".awd-builder/canonical/agents/refund-reviewer.md"

            def fake_run_agent(_gen, _prompt, cwd, **_kwargs):
                agent_file = Path(cwd) / agent_rel
                agent_file.parent.mkdir(parents=True, exist_ok=True)
                agent_file.write_text(
                    "---\nname: refund-reviewer\ndescription: Reviews\n---\nOriginal\n", encoding="utf-8"
                )
                return 0, "", ""

            with patch("awd_builder.scaffold.workflow.run_agent", side_effect=fake_run_agent):
                scaffold(plan, root, dry_run=False)

            # Maintainer manually edits the canonical agent
            custom_text = "---\nname: refund-reviewer\ndescription: Reviews\n---\nMaintainer custom rule\n"
            (root / agent_rel).write_text(custom_text, encoding="utf-8")

            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                scaffold(plan, root, dry_run=False)

            self.assertEqual((root / agent_rel).read_text(encoding="utf-8"), custom_text)
            self.assertIn("customized", stdout.getvalue())

    def test_build_workflow_plan_from_blueprint_prompt_omits_sop_and_requests_provenance(self):
        bp = {
            "name": "refund-triage",
            "generator": "claude-code",
            "harnesses": ["claude-code"],
            "sop": {
                "summary": "Triage customer refunds.",
                "trigger": "Customer submits refund request.",
                "blueprint_approved": True,
                "open_questions": [],
                "clarifications": [{"question": "Window?", "answer": "30 days"}],
                "steps": [
                    {
                        "id": "verify-eligibility",
                        "title": "Verify Eligibility",
                        "responsibility": "Check 30-day window.",
                        "agent_required": False,
                    }
                ],
            },
        }
        prompt = build_workflow_plan_from_blueprint_prompt(bp, blueprint_rel="blueprint.yaml")
        self.assertIn("workflow-plan.yaml", prompt)
        self.assertIn("sop_steps", prompt)
        self.assertIn("30 days", prompt)
        self.assertIn("blueprint: blueprint.yaml", prompt)

    def test_synthesize_workflow_plan_writes_plan_without_sop_section(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bp = {
                "name": "refund-triage",
                "generator": "claude-code",
                "harnesses": ["claude-code"],
                "sop": {
                    "summary": "Triage customer refunds.",
                    "trigger": "Customer submits refund request.",
                    "blueprint_approved": True,
                    "open_questions": [],
                    "steps": [
                        {
                            "id": "verify-eligibility",
                            "title": "Verify Eligibility",
                            "responsibility": "Check 30-day window.",
                        }
                    ],
                },
            }
            (root / "blueprint.yaml").write_text(yaml.safe_dump(bp, sort_keys=False), encoding="utf-8")
            generated_plan = {
                "name": "refund-triage",
                "generator": "claude-code",
                "harnesses": ["claude-code"],
                "agents": [
                    {
                        "name": "refund-reviewer",
                        "description": "Reviews refunds.",
                        "sop_steps": ["verify-eligibility"],
                    }
                ],
            }
            with patch(
                "awd_builder.scaffold.blueprint_init.run_agent",
                return_value=(0, yaml.safe_dump(generated_plan, sort_keys=False), ""),
            ):
                dest = synthesize_workflow_plan(root)
            self.assertEqual(dest, root / "workflow-plan.yaml")
            written = yaml.safe_load(dest.read_text(encoding="utf-8"))
            self.assertEqual(written["blueprint"], "blueprint.yaml")
            self.assertNotIn("sop", written)
            self.assertEqual(written["agents"][0]["sop_steps"], ["verify-eligibility"])

    def test_synthesize_persists_approval_only_after_success_and_not_on_dry_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            blueprint = {
                "name": "refund-triage",
                "generator": "claude-code",
                "harnesses": ["claude-code"],
                "sop": {
                    "summary": "Triage customer refunds.",
                    "trigger": "Customer submits refund request.",
                    "blueprint_approved": False,
                    "open_questions": [],
                    "steps": [
                        {
                            "id": "verify-eligibility",
                            "title": "Verify Eligibility",
                            "responsibility": "Check 30-day window.",
                        }
                    ],
                },
            }
            bp_path = root / "blueprint.yaml"
            bp_path.write_text(yaml.safe_dump(blueprint, sort_keys=False), encoding="utf-8")
            generated_plan = {
                "name": "refund-triage",
                "generator": "claude-code",
                "harnesses": ["claude-code"],
                "agents": [],
            }

            synthesize_workflow_plan(root, approve=True, dry_run=True, output_fn=lambda _: None)
            self.assertFalse(yaml.safe_load(bp_path.read_text(encoding="utf-8"))["sop"]["blueprint_approved"])
            self.assertFalse((root / "workflow-plan.yaml").exists())

            with (
                patch(
                    "awd_builder.scaffold.blueprint_init.run_agent",
                    return_value=(1, "", "synthesis failed"),
                ),
                self.assertRaises(WorkflowError),
            ):
                synthesize_workflow_plan(root, approve=True, output_fn=lambda _: None)
            self.assertFalse(yaml.safe_load(bp_path.read_text(encoding="utf-8"))["sop"]["blueprint_approved"])

            with patch(
                "awd_builder.scaffold.blueprint_init.run_agent",
                return_value=(0, yaml.safe_dump(generated_plan, sort_keys=False), ""),
            ):
                synthesize_workflow_plan(root, approve=True, output_fn=lambda _: None)

            self.assertTrue(yaml.safe_load(bp_path.read_text(encoding="utf-8"))["sop"]["blueprint_approved"])


if __name__ == "__main__":
    unittest.main()
