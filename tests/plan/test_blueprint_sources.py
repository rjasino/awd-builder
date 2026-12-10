"""Tests for resolve_plan_file() and sop.sources validation."""

import tempfile
import unittest
from pathlib import Path

from awd_builder.core.constants import BLUEPRINT_FILE, PLAN_FILE
from awd_builder.core.errors import WorkflowError
from awd_builder.plan.loader import load_blueprint, resolve_blueprint_file, resolve_plan_file
from awd_builder.plan.validation import validate_blueprint, validate_plan


def _plan_with_sources(sources):
    return {
        "name": "hiring-flow",
        "generator": "claude-code",
        "harnesses": ["claude-code"],
        "sop": {
            "summary": "Hiring workflow.",
            "trigger": "New requisition.",
            "blueprint_approved": True,
            "open_questions": [],
            "sources": sources,
            "steps": [
                {
                    "id": "shortlist",
                    "title": "Shortlist",
                    "responsibility": "Screen applicants.",
                }
            ],
        },
    }


class BlueprintSourcesTests(unittest.TestCase):
    def test_resolve_plan_file_defaults_to_workflow_plan_even_when_blueprint_exists(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(resolve_plan_file(root), root / PLAN_FILE)
            (root / BLUEPRINT_FILE).write_text("name: b\n", encoding="utf-8")
            self.assertEqual(resolve_plan_file(root), root / PLAN_FILE)
            (root / PLAN_FILE).write_text("name: a\n", encoding="utf-8")
            self.assertEqual(resolve_plan_file(root), root / PLAN_FILE)
            self.assertEqual(resolve_plan_file(root, "custom.yaml"), root / "custom.yaml")

    def test_resolve_and_load_blueprint_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(resolve_blueprint_file(root), root / BLUEPRINT_FILE)
            self.assertEqual(resolve_blueprint_file(root, "custom-bp.yaml"), root / "custom-bp.yaml")
            for unsafe_path in ("../outside.yaml", "/tmp/outside.yaml", "C:\\outside.yaml"):
                with self.subTest(path=unsafe_path), self.assertRaises(WorkflowError):
                    resolve_blueprint_file(root, unsafe_path)
            bp_path = root / BLUEPRINT_FILE
            bp_path.write_text(
                "name: hiring-flow\ngenerator: claude-code\nharnesses: [claude-code]\n"
                "sop:\n  summary: Hiring\n  trigger: New req\n"
                "  steps:\n    - id: shortlist\n      title: Shortlist\n      responsibility: Screen\n",
                encoding="utf-8",
            )
            bp = load_blueprint(bp_path)
            self.assertEqual(bp["name"], "hiring-flow")

    def test_valid_sop_sources_pass_validation(self):
        plan = _plan_with_sources(
            [
                {
                    "path": "docs/hiring-sop.pdf",
                    "sha256": "a" * 64,
                    "kind": "pdf",
                },
                {
                    "path": "docs/hiring-sop.clarifications.md",
                    "sha256": "0123456789abcdef" * 4,
                    "kind": "clarifications",
                },
            ]
        )
        validate_plan(plan)

    def test_rejects_unsafe_path_bad_sha_or_unknown_kind(self):
        bad_cases = [
            [{"path": "../escape.md", "sha256": "a" * 64, "kind": "text"}],
            [{"path": "docs/sop.md", "sha256": "not-a-sha", "kind": "text"}],
            [{"path": "docs/sop.md", "sha256": "a" * 64, "kind": "spreadsheet"}],
        ]
        for sources in bad_cases:
            with self.subTest(sources=sources):
                with self.assertRaises(WorkflowError):
                    validate_plan(_plan_with_sources(sources))


if __name__ == "__main__":
    unittest.main()
