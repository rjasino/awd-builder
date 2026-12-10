"""CLI tests for `awd-builder blueprint sync`."""

import contextlib
import hashlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml

from awd_builder.cli import main


class BlueprintCliTests(unittest.TestCase):
    def test_blueprint_sync_noop_and_approve(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sop = root / "sop.md"
            sop.write_text("Step 1: Shortlist.", encoding="utf-8")
            sha = hashlib.sha256(sop.read_bytes()).hexdigest()
            plan = {
                "name": "hiring-flow",
                "generator": "claude-code",
                "harnesses": ["claude-code"],
                "sop": {
                    "summary": "Hiring.",
                    "trigger": "Req opened.",
                    "blueprint_approved": True,
                    "open_questions": [],
                    "sources": [{"path": "sop.md", "sha256": sha, "kind": "text"}],
                    "steps": [{"id": "shortlist", "title": "Shortlist", "responsibility": "Screen."}],
                },
            }
            bp = root / "blueprint.yaml"
            bp.write_text(yaml.safe_dump(plan, sort_keys=False), encoding="utf-8")

            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                code = main(["blueprint", "sync", str(root)])
            self.assertEqual(code, 0)
            self.assertIn("up to date", stdout.getvalue())

            # Modify SOP and sync with --approve
            sop.write_text("Step 1: Shortlist.\nStep 2: Endorse.", encoding="utf-8")
            updated = dict(plan)
            updated["sop"] = dict(plan["sop"])
            updated["sop"]["steps"] = list(plan["sop"]["steps"]) + [
                {"id": "endorse", "title": "Endorse", "responsibility": "Final sign-off."}
            ]

            stdout2 = io.StringIO()
            with patch(
                "awd_builder.scaffold.blueprint_sync.run_agent",
                return_value=(0, yaml.safe_dump(updated, sort_keys=False), ""),
            ):
                with contextlib.redirect_stdout(stdout2):
                    code2 = main(["blueprint", "sync", str(root), "--approve"])
            self.assertEqual(code2, 0)
            saved = yaml.safe_load(bp.read_text(encoding="utf-8"))
            self.assertTrue(saved["sop"]["blueprint_approved"])
            self.assertEqual(len(saved["sop"]["steps"]), 2)

            # When workflow-plan.yaml also exists, blueprint sync still targets blueprint.yaml
            wf = root / "workflow-plan.yaml"
            wf.write_text("name: hiring-flow\ngenerator: claude-code\nharnesses: [claude-code]\n", encoding="utf-8")
            stdout3 = io.StringIO()
            with contextlib.redirect_stdout(stdout3):
                code3 = main(["blueprint", "sync", str(root)])
            self.assertEqual(code3, 0)
            self.assertIn("up to date", stdout3.getvalue())


if __name__ == "__main__":
    unittest.main()
