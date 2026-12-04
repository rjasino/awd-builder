"""Tests for resolve_plan_file() and sop.sources validation."""

import tempfile
import unittest
from pathlib import Path

from awd_builder.core.constants import BLUEPRINT_FILE, PLAN_FILE
from awd_builder.core.errors import WorkflowError
from awd_builder.plan.loader import resolve_plan_file
from awd_builder.plan.validation import validate_plan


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
    def test_resolve_plan_file_prefers_blueprint_over_workflow_plan(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(resolve_plan_file(root), root / PLAN_FILE)
            (root / PLAN_FILE).write_text("name: a\n", encoding="utf-8")
            self.assertEqual(resolve_plan_file(root), root / PLAN_FILE)
            (root / BLUEPRINT_FILE).write_text("name: b\n", encoding="utf-8")
            self.assertEqual(resolve_plan_file(root), root / BLUEPRINT_FILE)
            self.assertEqual(resolve_plan_file(root, "custom.yaml"), root / "custom.yaml")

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
