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

    def test_interview_sop_file_approve_writes_plan_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sop_file = root / "intake-sop.md"
            sop_file.write_text("Intake process: verify ID, route to specialist.", encoding="utf-8")
            plan = {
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
                            "mapping": {"scripts": ["verify-id"]},
                            "rationale": "Exact ID format check.",
                        }
                    ],
                },
                "scripts": [
                    {
                        "name": "verify-id",
                        "description": "Verify ID format.",
                        "runtime": "python",
                        "sop_steps": ["verify-id"],
                    }
                ],
            }
            stdout = io.StringIO()
            with patch(
                "awd_builder.scaffold.interview.run_agent",
                return_value=(0, yaml.safe_dump(plan, sort_keys=False), ""),
            ):
                with contextlib.redirect_stdout(stdout):
                    code = main(["scaffold", "interview", str(root), "--sop-file", str(sop_file), "--approve"])
            self.assertEqual(code, 0)
            self.assertTrue((root / "workflow-plan.yaml").is_file())
            self.assertIn("Blueprint approved", stdout.getvalue())
            self.assertFalse((root / ".awd-builder" / "canonical").exists())


if __name__ == "__main__":
    unittest.main()
