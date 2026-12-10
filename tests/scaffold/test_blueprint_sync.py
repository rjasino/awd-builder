"""Unit tests for SOP drift detection and incremental Layer 2 blueprint diffing."""

import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml

from awd_builder.core.errors import WorkflowError
from awd_builder.scaffold.blueprint_sync import detect_sop_drift, sync_blueprint


def _write_blueprint(root: Path, sop_text: str) -> tuple[Path, Path]:
    sop_path = root / "sop.md"
    sop_path.write_text(sop_text, encoding="utf-8")
    sha = hashlib.sha256(sop_path.read_bytes()).hexdigest()
    plan = {
        "name": "hiring-flow",
        "generator": "claude-code",
        "harnesses": ["claude-code"],
        "custom_metadata": "keep this",
        "sop": {
            "summary": "Hiring process.",
            "trigger": "Requisition opened.",
            "blueprint_approved": True,
            "open_questions": [],
            "sources": [{"path": "sop.md", "sha256": sha, "kind": "text"}],
            "steps": [
                {
                    "id": "shortlist",
                    "title": "Shortlist",
                    "responsibility": "Screen applicants.",
                }
            ],
        },
    }
    bp_path = root / "blueprint.yaml"
    bp_path.write_text(yaml.safe_dump(plan, sort_keys=False), encoding="utf-8")
    return sop_path, bp_path


class BlueprintSyncTests(unittest.TestCase):
    def test_detect_sop_drift_states(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sop_path, bp_path = _write_blueprint(root, "Step 1: Shortlist.")
            plan = yaml.safe_load(bp_path.read_text(encoding="utf-8"))
            self.assertEqual(detect_sop_drift(root, plan), "unchanged")

            sop_path.write_text("Step 1: Shortlist.\nStep 2: Interview.", encoding="utf-8")
            self.assertEqual(detect_sop_drift(root, plan), "modified")

            sop_path.unlink()
            with self.assertRaises(WorkflowError):
                detect_sop_drift(root, plan)

    def test_legacy_source_file_requires_reconciliation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "legacy.md"
            source.write_text("Legacy SOP", encoding="utf-8")
            plan = {"sop": {"source_file": "legacy.md"}}

            self.assertEqual(detect_sop_drift(root, plan), "modified")
            source.unlink()
            with self.assertRaisesRegex(WorkflowError, "tracked SOP source missing"):
                detect_sop_drift(root, plan)

    def test_sync_blueprint_proposes_diff_and_respects_approval(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sop_path, bp_path = _write_blueprint(root, "Step 1: Shortlist.")
            sop_path.write_text("Step 1: Shortlist.\nStep 2: Technical interview.", encoding="utf-8")

            original_yaml = bp_path.read_text(encoding="utf-8")
            updated_plan = yaml.safe_load(original_yaml)
            updated_plan["sop"]["steps"].append(
                {
                    "id": "interview",
                    "title": "Technical Interview",
                    "responsibility": "Conduct technical interview.",
                }
            )

            outputs = []
            with patch(
                "awd_builder.scaffold.blueprint_sync.run_agent",
                return_value=(0, yaml.safe_dump(updated_plan, sort_keys=False), ""),
            ):
                changed = sync_blueprint(
                    root,
                    plan_path=bp_path,
                    input_fn=lambda _: "reject",
                    output_fn=outputs.append,
                )

            self.assertFalse(changed)
            self.assertTrue(any("+" in line for line in outputs))
            saved = yaml.safe_load(bp_path.read_text(encoding="utf-8"))
            self.assertEqual(bp_path.read_text(encoding="utf-8"), original_yaml)
            self.assertTrue(saved["sop"]["blueprint_approved"])
            self.assertEqual(len(saved["sop"]["steps"]), 1)

    def test_sync_blueprint_defaults_to_blueprint_yaml_and_leaves_workflow_plan_untouched(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sop_path, bp_path = _write_blueprint(root, "Step 1: Shortlist.")
            wf_plan = root / "workflow-plan.yaml"
            wf_plan.write_text("name: hiring-flow\ngenerator: claude-code\nharnesses: [claude-code]\n", encoding="utf-8")
            sop_path.write_text("Step 1: Shortlist.\nStep 2: Offer.", encoding="utf-8")

            updated_bp = yaml.safe_load(bp_path.read_text(encoding="utf-8"))
            updated_bp["name"] = "changed-name"
            updated_bp["generator"] = "opencode"
            updated_bp["harnesses"] = ["opencode"]
            updated_bp["custom_metadata"] = "changed"
            updated_bp["sop"]["steps"].append(
                {"id": "offer", "title": "Offer", "responsibility": "Extend offer."}
            )
            with patch(
                "awd_builder.scaffold.blueprint_sync.run_agent",
                return_value=(0, yaml.safe_dump(updated_bp, sort_keys=False), ""),
            ):
                changed = sync_blueprint(root, approve=True, output_fn=lambda _: None)

            self.assertTrue(changed)
            saved_blueprint = yaml.safe_load(bp_path.read_text(encoding="utf-8"))
            self.assertEqual(saved_blueprint["name"], "hiring-flow")
            self.assertEqual(saved_blueprint["generator"], "claude-code")
            self.assertEqual(saved_blueprint["harnesses"], ["claude-code"])
            self.assertEqual(saved_blueprint["custom_metadata"], "keep this")
            self.assertEqual(
                wf_plan.read_text(encoding="utf-8"),
                "name: hiring-flow\ngenerator: claude-code\nharnesses: [claude-code]\n",
            )
            self.assertEqual(sop_path.read_text(encoding="utf-8"), "Step 1: Shortlist.\nStep 2: Offer.")

    def test_sync_preserves_clarifications_source_kind(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sop_path, bp_path = _write_blueprint(root, "Step 1: Shortlist.")
            companion = root / "sop.clarifications.md"
            companion.write_text("# Clarifications\nApproved by HR.", encoding="utf-8")
            plan = yaml.safe_load(bp_path.read_text(encoding="utf-8"))
            plan["sop"]["sources"].append(
                {
                    "path": companion.name,
                    "sha256": hashlib.sha256(companion.read_bytes()).hexdigest(),
                    "kind": "clarifications",
                }
            )
            bp_path.write_text(yaml.safe_dump(plan, sort_keys=False), encoding="utf-8")
            sop_path.write_text("Updated SOP", encoding="utf-8")

            with patch(
                "awd_builder.scaffold.blueprint_sync.run_agent",
                return_value=(0, yaml.safe_dump(plan, sort_keys=False), ""),
            ):
                changed = sync_blueprint(
                    root,
                    plan_path=bp_path,
                    input_fn=lambda _: "accept",
                    output_fn=lambda _: None,
                )

            self.assertTrue(changed)
            saved = yaml.safe_load(bp_path.read_text(encoding="utf-8"))
            source = next(item for item in saved["sop"]["sources"] if item["path"] == companion.name)
            self.assertEqual(source["kind"], "clarifications")


if __name__ == "__main__":
    unittest.main()
