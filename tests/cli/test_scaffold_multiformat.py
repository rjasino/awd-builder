"""CLI contract tests for multi-format --sop-file and --blueprint."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml

from awd_builder.cli import main


class ScaffoldMultiformatCliTests(unittest.TestCase):
    def test_repeatable_sop_file_and_blueprint_flag_writes_blueprint_yaml(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sop_md = root / "policy.md"
            sop_md.write_text("Shortlist candidates, then interview.", encoding="utf-8")
            flow_png = root / "flow.png"
            flow_png.write_bytes(b"\x89PNG\r\n\x1a\nflow")

            proposed_plan = {
                "name": "hiring-flow",
                "generator": "claude-code",
                "harnesses": ["claude-code"],
                "sop": {
                    "summary": "Hiring process.",
                    "trigger": "Requisition opened.",
                    "blueprint_approved": False,
                    "open_questions": [],
                    "steps": [
                        {
                            "id": "shortlist",
                            "title": "Shortlist",
                            "responsibility": "Screen applicants.",
                            "mapping": {"agents": ["screener"]},
                            "rationale": "Needs judgment.",
                        }
                    ],
                },
                "agents": [
                    {
                        "name": "screener",
                        "description": "Screen candidates.",
                        "sop_steps": ["shortlist"],
                    }
                ],
            }

            stdout = io.StringIO()
            with patch(
                "awd_builder.scaffold.interview.run_agent",
                return_value=(0, yaml.safe_dump(proposed_plan, sort_keys=False), ""),
            ):
                with contextlib.redirect_stdout(stdout):
                    code = main(
                        [
                            "scaffold",
                            "interview",
                            str(root),
                            "--sop-file",
                            str(sop_md),
                            "--sop-file",
                            str(flow_png),
                            "--blueprint",
                            "--approve",
                        ]
                    )

            self.assertEqual(code, 0)
            blueprint_path = root / "blueprint.yaml"
            self.assertTrue(blueprint_path.is_file())
            self.assertFalse((root / "workflow-plan.yaml").exists())
            saved = yaml.safe_load(blueprint_path.read_text(encoding="utf-8"))
            self.assertEqual([s["kind"] for s in saved["sop"]["sources"]], ["text", "image"])


if __name__ == "__main__":
    unittest.main()
