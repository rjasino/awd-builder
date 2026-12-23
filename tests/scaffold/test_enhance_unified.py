import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml

from awd_builder.core.errors import WorkflowError
from awd_builder.scaffold.enhance import (
    enhance_workflow,
    install_enhance_files,
    reconcile_canonical_from_plan,
)
from awd_builder.scaffold.manifest import (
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
        reviewer.write_text(
            "---\nname: reviewer\ndescription: Reviews pull requests\n---\n\nReview code.\n", encoding="utf-8"
        )
        custom = self.target / ".awd-builder/canonical/agents/custom-agent.md"
        custom.write_text("---\nname: custom-agent\ndescription: Custom agent\n---\n\nHand-edited.\n", encoding="utf-8")

        manifest = load_canonical_manifest(self.target)
        record_canonical_file(
            manifest, ".awd-builder/canonical/agents/reviewer.md", reviewer.read_bytes(), origin="generated"
        )
        # Record a different hash so custom-agent is detected as 'customized'
        record_canonical_file(
            manifest, ".awd-builder/canonical/agents/custom-agent.md", b"older-content", origin="generated"
        )
        save_canonical_manifest(self.target, manifest)

        (self.target / "blueprint.yaml").write_text(
            yaml.safe_dump(_sample_blueprint(), sort_keys=False), encoding="utf-8"
        )
        (self.target / "workflow-plan.yaml").write_text(
            yaml.safe_dump(_sample_plan(), sort_keys=False), encoding="utf-8"
        )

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
    def test_process_cascade_is_incremental_and_non_destructive(self, mock_run_agent, mock_reconcile_agent, mock_sync):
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
                sec_file.write_text(
                    "---\nname: security-auditor\ndescription: Audits security\n---\n\nAudit.\n", encoding="utf-8"
                )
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
        self.assertIn(
            "Hand-edited.", (self.target / ".awd-builder/canonical/agents/custom-agent.md").read_text(encoding="utf-8")
        )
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
        self.assertIn(
            "Hand-edited.", (self.target / ".awd-builder/canonical/agents/custom-agent.md").read_text(encoding="utf-8")
        )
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

    @patch("awd_builder.scaffold.reconcile.run_agent")
    def test_reconcile_preserves_untracked_files(self, mock_run_agent):
        untracked = self.target / ".awd-builder/canonical/agents/new-agent.md"
        untracked.write_text("manual content\n", encoding="utf-8")
        old_plan = _sample_plan()
        new_plan = _sample_plan()
        new_plan["agents"].append({"name": "new-agent", "description": "New", "instructions": "New instructions."})

        reconcile_canonical_from_plan(self.target, old_plan, new_plan, output_fn=lambda _: None)

        mock_run_agent.assert_not_called()
        self.assertEqual(untracked.read_text(encoding="utf-8"), "manual content\n")

    @patch("awd_builder.scaffold.reconcile.run_agent")
    def test_script_runtime_change_migrates_entrypoint_and_updates_spec(self, mock_run_agent):
        old_script = {
            "name": "check",
            "description": "Check a value",
            "runtime": "python",
        }
        new_script = {**old_script, "runtime": "shell", "description": "Check a value safely"}
        script_dir = self.target / ".awd-builder/canonical/scripts/check"
        script_dir.mkdir(parents=True)
        old_entry = script_dir / "run.py"
        old_entry.write_text("print('old')\n", encoding="utf-8")
        spec = script_dir / "spec.yaml"
        spec.write_text(
            "name: check\ndescription: Check a value\nruntime: python\nentrypoint: run.py\n",
            encoding="utf-8",
        )
        manifest = load_canonical_manifest(self.target)
        record_canonical_file(manifest, old_entry.relative_to(self.target).as_posix(), old_entry.read_bytes())
        record_canonical_file(manifest, spec.relative_to(self.target).as_posix(), spec.read_bytes())
        save_canonical_manifest(self.target, manifest)

        def fake_agent(generator, prompt, target, write=False, **kwargs):
            self.assertTrue(write)
            (Path(target) / ".awd-builder/canonical/scripts/check/run.sh").write_text(
                "#!/usr/bin/env sh\nprintf '{\"ok\": true}\\n'\n", encoding="utf-8"
            )
            return (0, "", "")

        mock_run_agent.side_effect = fake_agent
        reconcile_canonical_from_plan(
            self.target,
            {"scripts": [old_script]},
            {"scripts": [new_script]},
            output_fn=lambda _: None,
        )

        self.assertFalse(old_entry.exists())
        self.assertTrue((script_dir / "run.sh").is_file())
        updated_spec = yaml.safe_load(spec.read_text(encoding="utf-8"))
        self.assertEqual(updated_spec["runtime"], "shell")
        self.assertEqual(updated_spec["entrypoint"], "run.sh")

    def test_pruning_script_removes_spec_and_entrypoint(self):
        old_script = {"name": "obsolete", "description": "Old", "runtime": "python"}
        script_dir = self.target / ".awd-builder/canonical/scripts/obsolete"
        script_dir.mkdir(parents=True)
        entry = script_dir / "run.py"
        spec = script_dir / "spec.yaml"
        entry.write_text("print('old')\n", encoding="utf-8")
        spec.write_text("name: obsolete\nruntime: python\nentrypoint: run.py\n", encoding="utf-8")
        manifest = load_canonical_manifest(self.target)
        record_canonical_file(manifest, entry.relative_to(self.target).as_posix(), entry.read_bytes())
        record_canonical_file(manifest, spec.relative_to(self.target).as_posix(), spec.read_bytes())
        save_canonical_manifest(self.target, manifest)

        reconcile_canonical_from_plan(
            self.target, {"scripts": [old_script]}, {"scripts": []}, prune=True, output_fn=lambda _: None
        )

        self.assertFalse(entry.exists())
        self.assertFalse(spec.exists())
        self.assertNotIn(entry.relative_to(self.target).as_posix(), load_canonical_manifest(self.target)["files"])
        self.assertNotIn(spec.relative_to(self.target).as_posix(), load_canonical_manifest(self.target)["files"])

    @patch("awd_builder.scaffold.reconcile.run_agent")
    def test_reconcile_preserves_untracked_script_and_gate_files(self, mock_run_agent):
        script = {"name": "check", "description": "Check", "runtime": "python"}
        script_spec = self.target / ".awd-builder/canonical/scripts/check/spec.yaml"
        script_entry = self.target / ".awd-builder/canonical/scripts/check/run.py"
        script_spec.parent.mkdir(parents=True)
        script_spec.write_text("manual spec\n", encoding="utf-8")
        script_entry.write_text("manual script\n", encoding="utf-8")
        gate = {"name": "pre-check", "kind": "approval", "applies_to": ["agent/reviewer"]}
        gate_path = self.target / ".awd-builder/canonical/gates/pre-check.yaml"
        gate_path.parent.mkdir(parents=True)
        gate_path.write_text("manual gate\n", encoding="utf-8")

        reconcile_canonical_from_plan(
            self.target,
            {"scripts": [script], "gates": [gate]},
            {
                "scripts": [{**script, "description": "Updated"}],
                "gates": [{**gate, "when": "after"}],
            },
            output_fn=lambda _: None,
        )

        mock_run_agent.assert_not_called()
        self.assertEqual(script_spec.read_text(encoding="utf-8"), "manual spec\n")
        self.assertEqual(script_entry.read_text(encoding="utf-8"), "manual script\n")
        self.assertEqual(gate_path.read_text(encoding="utf-8"), "manual gate\n")

    def test_pruning_preserves_untracked_script_files(self):
        script_dir = self.target / ".awd-builder/canonical/scripts/obsolete"
        script_dir.mkdir(parents=True)
        entry = script_dir / "run.py"
        spec = script_dir / "spec.yaml"
        entry.write_text("manual script\n", encoding="utf-8")
        spec.write_text("manual spec\n", encoding="utf-8")

        reconcile_canonical_from_plan(
            self.target,
            {"scripts": [{"name": "obsolete", "description": "Old"}]},
            {"scripts": []},
            prune=True,
            output_fn=lambda _: None,
        )

        self.assertTrue(entry.is_file())
        self.assertTrue(spec.is_file())

    @patch("awd_builder.scaffold.reconcile.run_agent")
    def test_reconcile_failure_restores_canonical_files_and_manifest(self, mock_run_agent):
        old_plan = _sample_plan()
        new_plan = _sample_plan()
        new_plan["agents"][0]["instructions"] = "Updated instructions."
        original_file = self.target / ".awd-builder/canonical/agents/reviewer.md"
        original_content = original_file.read_text(encoding="utf-8")
        original_manifest = (self.target / ".awd-builder/canonical-manifest.json").read_text(encoding="utf-8")
        mock_run_agent.side_effect = lambda *args, **kwargs: (
            original_file.write_text("partial change\n", encoding="utf-8"),
            "",
            "",
        )

        with self.assertRaises(WorkflowError):
            reconcile_canonical_from_plan(self.target, old_plan, new_plan, output_fn=lambda _: None)

        self.assertEqual(original_file.read_text(encoding="utf-8"), original_content)
        self.assertEqual(
            (self.target / ".awd-builder/canonical-manifest.json").read_text(encoding="utf-8"), original_manifest
        )

    @patch("awd_builder.scaffold.enhance.run_agent")
    def test_dry_run_classification_does_not_call_generator(self, mock_run_agent):
        output = []
        enhance_workflow(
            self.target,
            request_arg="Improve the review workflow",
            scope_arg="auto",
            dry_run=True,
            output_fn=output.append,
        )
        enhance_workflow(
            self.target,
            request_arg="Improve the review workflow",
            scope_arg="component",
            dry_run=True,
            output_fn=output.append,
        )

        mock_run_agent.assert_not_called()
        self.assertEqual(sum("classification prompt" in line for line in output), 2)

    @patch("awd_builder.sync.enhance.sync_workflow")
    @patch("awd_builder.sync.enhance.run_agent")
    @patch("awd_builder.scaffold.enhance.classify_enhancement_scope")
    def test_classifier_selected_untracked_file_is_protected(self, mock_classify, mock_run_agent, mock_sync):
        untracked = self.target / ".awd-builder/canonical/agents/selected.md"
        untracked.write_text("manual content\n", encoding="utf-8")
        mock_classify.return_value = (
            "component",
            "This is a component request.",
            [".awd-builder/canonical/agents/selected.md"],
        )

        enhance_workflow(
            self.target,
            request_arg="Improve the selected component",
            scope_arg="component",
            approve=True,
            output_fn=lambda _: None,
        )

        mock_classify.assert_called_once()
        mock_run_agent.assert_not_called()
        mock_sync.assert_not_called()
        self.assertEqual(untracked.read_text(encoding="utf-8"), "manual content\n")

    @patch("awd_builder.scaffold.enhance.reconcile_canonical_from_plan")
    @patch("awd_builder.scaffold.enhance.run_agent")
    def test_plan_and_process_sources_roll_back_when_reconciliation_fails(self, mock_run_agent, mock_reconcile):
        updated_bp = _sample_blueprint()
        updated_bp["sop"]["steps"][0]["responsibility"] = "Updated responsibility."
        updated_plan = _sample_plan()
        updated_plan["agents"][0]["instructions"] = "Updated instructions."
        mock_run_agent.side_effect = [
            (0, yaml.safe_dump(updated_bp, sort_keys=False), ""),
            (0, yaml.safe_dump(updated_plan, sort_keys=False), ""),
        ]
        mock_reconcile.side_effect = RuntimeError("reconciliation failed")
        original_bp = (self.target / "blueprint.yaml").read_text(encoding="utf-8")
        original_plan = (self.target / "workflow-plan.yaml").read_text(encoding="utf-8")

        with self.assertRaisesRegex(RuntimeError, "reconciliation failed"):
            enhance_workflow(
                self.target,
                request_arg="Update the review responsibility",
                scope_arg="process",
                approve=True,
                output_fn=lambda _: None,
            )

        self.assertEqual((self.target / "blueprint.yaml").read_text(encoding="utf-8"), original_bp)
        self.assertEqual((self.target / "workflow-plan.yaml").read_text(encoding="utf-8"), original_plan)

    @patch("awd_builder.scaffold.enhance._sync_after_enhance")
    @patch("awd_builder.scaffold.enhance.reconcile_canonical_from_plan")
    @patch("awd_builder.scaffold.enhance.synthesize_workflow_plan")
    @patch("awd_builder.scaffold.enhance.run_agent")
    def test_process_enhancement_synthesizes_missing_plan_from_blueprint(
        self, mock_run_agent, mock_synthesize, mock_reconcile, mock_sync
    ):
        (self.target / "workflow-plan.yaml").unlink()
        updated_bp = _sample_blueprint()
        updated_bp["sop"]["steps"][0]["responsibility"] = "Updated responsibility."
        mock_run_agent.return_value = (0, yaml.safe_dump(updated_bp, sort_keys=False), "")
        new_plan = _sample_plan()

        def synthesize(target, **kwargs):
            plan_path = Path(target) / "workflow-plan.yaml"
            plan_path.write_text(yaml.safe_dump(new_plan, sort_keys=False), encoding="utf-8")
            return plan_path

        mock_synthesize.side_effect = synthesize

        enhance_workflow(
            self.target,
            request_arg="Update the review responsibility",
            scope_arg="process",
            approve=True,
            output_fn=lambda _: None,
        )

        self.assertEqual(mock_run_agent.call_args.args[0], "opencode")
        mock_synthesize.assert_called_once()
        self.assertEqual(mock_reconcile.call_args.args[1], {})
        self.assertEqual(mock_reconcile.call_args.args[2], new_plan)
        mock_sync.assert_called_once()

    @patch("awd_builder.scaffold.enhance.classify_enhancement_scope")
    @patch("awd_builder.sync.enhance.sync_workflow")
    @patch("awd_builder.sync.enhance.run_agent")
    def test_classifier_enhancement_refreshes_manifest_hash_and_metadata(
        self, mock_run_agent, mock_sync, mock_classify
    ):
        reviewer = self.target / ".awd-builder/canonical/agents/reviewer.md"
        manifest = load_canonical_manifest(self.target)
        record_canonical_file(
            manifest,
            ".awd-builder/canonical/agents/reviewer.md",
            reviewer.read_bytes(),
            origin="generated",
            sop_steps=["review-pr"],
        )
        save_canonical_manifest(self.target, manifest)
        mock_classify.return_value = (
            "component",
            "This is a component request.",
            [".awd-builder/canonical/agents/reviewer.md"],
        )

        def fake_agent(generator, prompt, target, write=False, **kwargs):
            self.assertTrue(write)
            reviewer.write_text("enhanced reviewer instructions\n", encoding="utf-8")
            return (0, "", "")

        mock_run_agent.side_effect = fake_agent

        enhance_workflow(
            self.target,
            request_arg="Improve the review instructions",
            scope_arg="auto",
            approve=True,
            output_fn=lambda _: None,
        )

        updated_manifest = load_canonical_manifest(self.target)
        record = updated_manifest["files"][".awd-builder/canonical/agents/reviewer.md"]
        self.assertEqual(record["sha256"], hashlib.sha256(reviewer.read_bytes()).hexdigest())
        self.assertEqual(record["origin"], "generated")
        self.assertEqual(record["sop_steps"], ["review-pr"])
        mock_sync.assert_called_once()

    def test_non_process_scope_still_requires_workflow_plan(self):
        (self.target / "workflow-plan.yaml").unlink()

        with self.assertRaisesRegex(WorkflowError, "workflow-plan.yaml not found"):
            enhance_workflow(
                self.target,
                request_arg="Improve the workflow plan",
                scope_arg="plan",
                output_fn=lambda _: None,
            )

    @patch("awd_builder.scaffold.enhance.sync_workflow")
    @patch("awd_builder.scaffold.enhance.run_agent")
    def test_decline_confirmation_leaves_files_unchanged(self, mock_run_agent, mock_sync):
        updated_plan = _sample_plan()
        updated_plan["gates"] = [
            {
                "name": "pre-check",
                "kind": "approval",
                "when": "before",
                "on_fail": "block",
                "applies_to": ["agent/reviewer"],
                "message": "Confirm",
            }
        ]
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

    @patch("awd_builder.scaffold.enhance.sync_workflow")
    @patch("awd_builder.scaffold.reconcile.run_agent")
    @patch("awd_builder.scaffold.enhance.run_agent")
    def test_process_enhance_extracts_yaml_wrapped_in_plan_prose(self, mock_run_agent, mock_reconcile_agent, mock_sync):
        updated_bp = _sample_blueprint()
        updated_bp["sop"]["summary"] = "Review, scan, and ship changes."
        bp_yaml = yaml.safe_dump(updated_bp, sort_keys=False)
        plan_yaml = yaml.safe_dump(_sample_plan(), sort_keys=False)

        mock_run_agent.side_effect = [
            (
                0,
                "Please review the plan and confirm:\n```yaml\n" + bp_yaml + "```\n",
                "",
            ),
            (0, plan_yaml, ""),
        ]
        mock_reconcile_agent.return_value = (0, "", "")

        enhance_workflow(
            self.target,
            request_arg="Update SOP summary",
            scope_arg="process",
            approve=True,
            output_fn=lambda _: None,
        )

        saved_bp = yaml.safe_load((self.target / "blueprint.yaml").read_text(encoding="utf-8"))
        self.assertEqual(saved_bp["sop"]["summary"], "Review, scan, and ship changes.")
        mock_sync.assert_called_once()


if __name__ == "__main__":
    unittest.main()
