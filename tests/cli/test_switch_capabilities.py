"""CLI tests for capability reporting on `awd-builder sync` and `awd-builder switch`."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import yaml

from awd_builder.cli import main


def _write_sop_project(root: Path) -> None:
    plan = {
        "name": "refund-triage",
        "generator": "claude-code",
        "harnesses": ["claude-code", "codex"],
        "sop": {
            "summary": "Triage refunds.",
            "trigger": "Refund requested.",
            "blueprint_approved": True,
            "open_questions": [],
            "steps": [
                {
                    "id": "approve-payout",
                    "title": "Approve Payout",
                    "responsibility": "Require human approval.",
                    "mapping": {"agents": ["reviewer"], "gates": ["require-approval"]},
                }
            ],
        },
        "agents": [{"name": "reviewer", "description": "Review refunds", "sop_steps": ["approve-payout"]}],
        "gates": [
            {
                "name": "require-approval",
                "kind": "approval",
                "applies_to": ["agent/reviewer"],
                "sop_steps": ["approve-payout"],
            }
        ],
    }
    (root / "workflow-plan.yaml").write_text(yaml.safe_dump(plan, sort_keys=False), encoding="utf-8")
    agent_dir = root / ".awd-builder" / "canonical" / "agents"
    agent_dir.mkdir(parents=True, exist_ok=True)
    (agent_dir / "reviewer.md").write_text("---\nname: reviewer\ndescription: Review refunds\n---\nBody\n", encoding="utf-8")
    gate_dir = root / ".awd-builder" / "canonical" / "gates"
    gate_dir.mkdir(parents=True, exist_ok=True)
    (gate_dir / "require-approval.yaml").write_text(
        yaml.safe_dump(plan["gates"][0], sort_keys=False), encoding="utf-8"
    )
    evals_dir = root / "evals"
    evals_dir.mkdir(parents=True, exist_ok=True)
    (evals_dir / "outcomes.yaml").write_text(
        "cases:\n  - id: c1\n    kind: gate\n    gate: require-approval\n", encoding="utf-8"
    )


class SwitchCapabilitiesCliTests(unittest.TestCase):
    def test_sync_and_switch_report_capabilities_and_preserve_sop_and_evals(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_sop_project(root)
            plan_before = (root / "workflow-plan.yaml").read_text(encoding="utf-8")
            evals_before = (root / "evals" / "outcomes.yaml").read_text(encoding="utf-8")

            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                code = main(["switch", "codex", str(root)])
            self.assertEqual(code, 0)
            output = stdout.getvalue()
            self.assertIn("Capability report:", output)
            self.assertIn("instruction (prompt-only)", output)
            self.assertEqual((root / "workflow-plan.yaml").read_text(encoding="utf-8"), plan_before)
            self.assertEqual((root / "evals" / "outcomes.yaml").read_text(encoding="utf-8"), evals_before)


if __name__ == "__main__":
    unittest.main()
