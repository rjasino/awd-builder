import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from awd_builder.scaffold.enhance import (  # noqa: E402
    enhance_workflow,
    install_enhance_files,
    reconcile_canonical_from_plan,
)
from awd_builder.scaffold.manifest import (  # noqa: E402
    load_canonical_manifest,
    record_canonical_file,
    save_canonical_manifest,
)


def _sample_blueprint():
    return {
        "name": "sample",
        "generator": "opencode",
        "harnesses": ["opencode", "claude-code"],
        "sop": {
            "summary": "Review and ship changes.",
            "trigger": "PR opened",
            "actors": ["Reviewer"],
            "blueprint_approved": True,
            "open_questions": [],
            "steps": [
                {
                    "id": "review-pr",
                    "title": "Review PR",
                    "responsibility": "Check code quality.",
                    "kind": "agent",
                    "inputs": ["diff"],
                    "outputs": ["review"],
                    "exceptions": [],
                    "approvals": [],
                    "rationale": "Requires judgment.",
                }
            ],
            "rules": [],
            "approvals": [],
        },
    }


def _sample_plan():
    return {
        "name": "sample",
        "generator": "opencode",
        "harnesses": ["opencode", "claude-code"],
        "agents": [
            {
                "name": "reviewer",
                "description": "Reviews pull requests",
                "instructions": "Review code quality.",
                "sop_steps": ["review-pr"],
            },
            {
                "name": "custom-agent",
                "description": "Custom agent",
                "instructions": "Original instructions.",
            },
        ],
        "skills": [],
        "commands": [],
    }


class UnifiedEnhanceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.target = Path(self.temp.name)
        (self.target / ".awd-builder/canonical/agents").mkdir(parents=True)
        reviewer = self.target / ".awd-builder/canonical/agents/reviewer.md"
        reviewer.write_text("---\nname: reviewer\ndescription: Reviews pull requests\n---\n\nReview code.\n", encoding="utf-8")
        custom = self.target / ".awd-builder/canonical/agents/custom-agent.md"
        custom.write_text("---\nname: custom-agent\ndescription: Custom agent\n---\n\nHand-edited.\n", encoding="utf-8")

        manifest = load_canonical_manifest(self.target)
        record_canonical_file(manifest, ".awd-builder/canonical/agents/reviewer.md", reviewer.read_bytes(), origin="generated")
        # Record a different hash so custom-agent is detected as 'customized'
        record_canonical_file(manifest, ".awd-builder/canonical/agents/custom-agent.md", b"older-content", origin="generated")
        save_canonical_manifest(self.target, manifest)

        (self.target / "blueprint.yaml").write_text(yaml.safe_dump(_sample_blueprint(), sort_keys=False), encoding="utf-8")
        (self.target / "workflow-plan.yaml").write_text(yaml.safe_dump(_sample_plan(), sort_keys=False), encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def test_install_enhance_files_is_non_destructive(self):
        install_enhance_files(self.target, dry_run=False)
        skill_file = self.target / ".awd-builder/canonical/skills/workflow-enhance/SKILL.md"
        cmd_file = self.target / ".awd-builder/canonical/commands/enhance.md"
        self.assertTrue(skill_file.is_file())
        self.assertTrue(cmd_file.is_file())

        cmd_file.write_text("custom /enhance\n", encoding="utf-8")
        install_enhance_files(self.target, dry_run=False)
        self.assertEqual(cmd_file.read_text(encoding="utf-8"), "custom /enhance\n")

    @patch("awd_builder.scaffold.enhance.sync_workflow")
    @patch("awd_builder.scaffold.reconcile.run_agent")
    @patch("awd_builder.scaffold.enhance.run_agent")
    def test_process_cascade_is_incremental_and_non_destructive(
        self, mock_run_agent, mock_reconcile_agent, mock_sync
    ):
        updated_bp = _sample_blueprint()
        updated_bp["sop"]["steps"].append(
            {
                "id": "security-scan",
                "title": "Security Scan",
                "responsibility": "Run security checks.",
                "kind": "agent",
                "inputs": ["diff"],
                "outputs": ["report"],
                "exceptions": [],
                "approvals": [],
                "rationale": "Security policy.",
            }
        )
        updated_plan = _sample_plan()
        updated_plan["agents"].append(
            {
                "name": "security-auditor",
                "description": "Audits security",
                "instructions": "Run security checks.",
                "sop_steps": ["security-scan"],
            }
        )

        def fake_agent(generator, prompt, target, write=False, **kwargs):
            if "Classify the workflow enhancement request" in prompt:
                return (0, "scope: process\nrationale: Adds a new SOP step\ntarget_files: []\n", "")
            if "Incrementally update the existing SOP blueprint.yaml" in prompt:
                return (0, yaml.safe_dump(updated_bp, sort_keys=False), "")
            if "Incrementally update the existing workflow-plan.yaml" in prompt:
                return (0, yaml.safe_dump(updated_plan, sort_keys=False), "")
            if write:
                sec_file = Path(target) / ".awd-builder/canonical/agents/security-auditor.md"
                sec_file.write_text("---\nname: security-auditor\ndescription: Audits security\n---\n\nAudit.\n", encoding="utf-8")
                return (0, "", "")
            return (1, "", "unexpected prompt")

        mock_run_agent.side_effect = fake_agent
        mock_reconcile_agent.side_effect = fake_agent

        enhance_workflow(
            self.target,
            request_arg="Add a security scan step to the SOP",
            scope_arg="auto",
            approve=True,
            output_fn=lambda _: None,
        )

        # Unaffected canonical files were NOT touched; new agent was created; sync ran once
        self.assertTrue((self.target / ".awd-builder/canonical/agents/security-auditor.md").is_file())
        self.assertIn("Hand-edited.", (self.target / ".awd-builder/canonical/agents/custom-agent.md").read_text(encoding="utf-8"))
        mock_sync.assert_called_once()

    @patch("awd_builder.scaffold.reconcile.run_agent")
    def test_reconcile_preserves_customized_and_respects_prune(self, mock_run_agent):
        old_plan = _sample_plan()
        new_plan = _sample_plan()
        # Modify customized agent + remove reviewer
        new_plan["agents"] = [
            {
                "name": "custom-agent",
                "description": "Updated description",
                "instructions": "New instructions.",
            }
        ]

        messages = []
        reconcile_canonical_from_plan(
            self.target,
            old_plan,
            new_plan,
            force=False,
            prune=False,
            output_fn=messages.append,
        )
        mock_run_agent.assert_not_called()
        self.assertTrue((self.target / ".awd-builder/canonical/agents/reviewer.md").is_file())
        self.assertIn("Hand-edited.", (self.target / ".awd-builder/canonical/agents/custom-agent.md").read_text(encoding="utf-8"))
        self.assertTrue(any("preserved customized" in m for m in messages))
        self.assertTrue(any("pass --prune to delete" in m for m in messages))

        # With prune=True, unchanged removed file is deleted
        reconcile_canonical_from_plan(
            self.target,
            old_plan,
            new_plan,
            force=False,
            prune=True,
            output_fn=lambda _: None,
        )
        self.assertFalse((self.target / ".awd-builder/canonical/agents/reviewer.md").is_file())

    @patch("awd_builder.scaffold.enhance.sync_workflow")
    @patch("awd_builder.scaffold.enhance.run_agent")
    def test_decline_confirmation_leaves_files_unchanged(self, mock_run_agent, mock_sync):
        updated_plan = _sample_plan()
        updated_plan["gates"] = [{"name": "pre-check", "kind": "approval", "when": "before", "on_fail": "block", "applies_to": ["agent/reviewer"], "message": "Confirm"}]
        mock_run_agent.return_value = (0, yaml.safe_dump(updated_plan, sort_keys=False), "")

        before = (self.target / "workflow-plan.yaml").read_text(encoding="utf-8")
        enhance_workflow(
            self.target,
            request_arg="Add approval gate",
            scope_arg="plan",
            approve=False,
            input_fn=lambda _: "n",
            output_fn=lambda _: None,
        )
        self.assertEqual((self.target / "workflow-plan.yaml").read_text(encoding="utf-8"), before)
        mock_sync.assert_not_called()


if __name__ == "__main__":
    unittest.main()
