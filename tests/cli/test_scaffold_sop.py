"""CLI contract tests for SOP-first `awd-builder scaffold interview`."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml

from awd_builder.cli import main


class ScaffoldSopCliTests(unittest.TestCase):
    def test_interview_sop_file_dry_run_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sop_file = root / "intake-sop.md"
            sop_file.write_text("Intake process: verify ID, route to specialist.", encoding="utf-8")
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                code = main(["scaffold", "interview", str(root), "--sop-file", str(sop_file), "--dry-run"])
            self.assertEqual(code, 0)
            self.assertFalse((root / "workflow-plan.yaml").exists())
            self.assertIn("Intake process", stdout.getvalue())

    def test_interview_sop_file_approve_writes_blueprint_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sop_file = root / "intake-sop.md"
            sop_file.write_text("Intake process: verify ID, route to specialist.", encoding="utf-8")
            blueprint = {
                "name": "intake-workflow",
                "generator": "claude-code",
                "harnesses": ["claude-code"],
                "sop": {
                    "summary": "Intake process.",
                    "trigger": "New intake arrives.",
                    "blueprint_approved": False,
                    "open_questions": [],
                    "steps": [
                        {
                            "id": "verify-id",
                            "title": "Verify ID",
                            "responsibility": "Verify requester identity.",
                            "agent_required": False,
                            "rationale": "Exact ID format check.",
                        }
                    ],
                },
            }
            stdout = io.StringIO()
            stderr = io.StringIO()
            with (
                patch(
                    "awd_builder.scaffold.interview.run_agent",
                    return_value=(0, yaml.safe_dump(blueprint, sort_keys=False), ""),
                ),
                contextlib.redirect_stdout(stdout),
                contextlib.redirect_stderr(stderr),
            ):
                code = main(
                    ["scaffold", "interview", str(root), "--sop-file", str(sop_file), "--approve", "--blueprint"]
                )
            self.assertEqual(code, 0)
            self.assertTrue((root / "blueprint.yaml").is_file())
            self.assertFalse((root / "workflow-plan.yaml").exists())
            self.assertIn("Blueprint approved", stdout.getvalue())
            self.assertIn("scaffold init", stdout.getvalue())
            self.assertIn("deprecated", stderr.getvalue())
            self.assertFalse((root / ".awd-builder" / "canonical").exists())

    def test_init_from_blueprint_synthesizes_workflow_plan(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bp = {
                "name": "intake-workflow",
                "generator": "claude-code",
                "harnesses": ["claude-code"],
                "sop": {
                    "summary": "Intake process.",
                    "trigger": "New intake arrives.",
                    "blueprint_approved": False,
                    "open_questions": [],
                    "steps": [
                        {
                            "id": "verify-id",
                            "title": "Verify ID",
                            "responsibility": "Verify requester identity.",
                        }
                    ],
                },
            }
            (root / "blueprint.yaml").write_text(yaml.safe_dump(bp, sort_keys=False), encoding="utf-8")

            # Unapproved without --approve fails
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                code = main(["scaffold", "init", str(root)])
            self.assertEqual(code, 2)

            # Dry run prints prompt without writing
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                code = main(["scaffold", "init", str(root), "--approve", "--dry-run"])
            self.assertEqual(code, 0)
            self.assertFalse((root / "workflow-plan.yaml").exists())
            self.assertIn("verify-id", stdout.getvalue())

            # With --approve writes workflow-plan.yaml
            generated = {
                "name": "intake-workflow",
                "generator": "claude-code",
                "harnesses": ["claude-code"],
                "commands": [
                    {
                        "name": "intake",
                        "description": "Run intake.",
                        "sop_steps": ["verify-id"],
                    }
                ],
            }
            stdout = io.StringIO()
            with (
                patch(
                    "awd_builder.scaffold.blueprint_init.run_agent",
                    return_value=(0, yaml.safe_dump(generated, sort_keys=False), ""),
                ),
                contextlib.redirect_stdout(stdout),
            ):
                code = main(["scaffold", "init", str(root), "--approve"])
            self.assertEqual(code, 0)
            self.assertTrue((root / "workflow-plan.yaml").is_file())
            self.assertIn("scaffold run", stdout.getvalue())

            # Existing workflow-plan.yaml without --force fails
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                code = main(["scaffold", "init", str(root)])
            self.assertEqual(code, 2)

    def test_init_without_blueprint_preserves_template_preset(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                code = main(["scaffold", "init", str(root), "--template", "general"])
            self.assertEqual(code, 0)
            self.assertTrue((root / "workflow-plan.yaml").is_file())
            self.assertIn("template: general", stdout.getvalue())

    def test_scaffold_run_reads_workflow_plan_and_guides_when_only_blueprint_exists(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bp = {
                "name": "intake-workflow",
                "generator": "claude-code",
                "harnesses": ["claude-code"],
                "sop": {
                    "summary": "Intake process.",
                    "trigger": "New intake arrives.",
                    "blueprint_approved": True,
                    "open_questions": [],
                    "steps": [
                        {
                            "id": "verify-id",
                            "title": "Verify ID",
                            "responsibility": "Verify requester identity.",
                        }
                    ],
                },
            }
            (root / "blueprint.yaml").write_text(yaml.safe_dump(bp, sort_keys=False), encoding="utf-8")

            # Only blueprint.yaml exists -> scaffold run guides user to run scaffold init
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                code = main(["scaffold", "run", str(root)])
            self.assertEqual(code, 2)
            self.assertIn("scaffold init", stderr.getvalue())

            # When workflow-plan.yaml also exists -> scaffold run uses workflow-plan.yaml
            plan = {
                "name": "plan-name-wins",
                "generator": "claude-code",
                "harnesses": ["claude-code"],
                "agents": [],
                "skills": [],
                "commands": [],
            }
            (root / "workflow-plan.yaml").write_text(yaml.safe_dump(plan, sort_keys=False), encoding="utf-8")
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                code = main(["scaffold", "run", str(root), "--dry-run"])
            self.assertEqual(code, 0)
            self.assertIn("plan-name-wins", stdout.getvalue())


if __name__ == "__main__":
    unittest.main()
