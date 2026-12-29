"""Tests for SOP-first onboarding, optional mode, structured profile, and sync-time gate."""

import json
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import yaml

from awd_builder.core.constants import (
    CANONICAL_AGENTS,
    CANONICAL_COMMANDS,
    CANONICAL_SKILLS,
    ONBOARDING_SCHEMA_FILE,
    ONBOARDING_SKILL_NAME,
    PROFILE_FILE,
)
from awd_builder.core.errors import WorkflowError
from awd_builder.plan.validation import check_sop_onboarding
from awd_builder.scaffold.interview_prompt import build_interview_prompt
from awd_builder.scaffold.onboarding import install_onboarding_files
from awd_builder.scaffold.prompts import build_blueprint_update_prompt, build_sop_blueprint_prompt
from awd_builder.scaffold.workflow import scaffold
from awd_builder.sync.gates import append_gate_instructions, load_onboarding_gate, matching_gates
from awd_builder.sync.outputs import build_outputs


def _sample_sop(**onboarding_overrides):
    onboarding = {
        "required": True,
        "schema_version": 1,
        "audience": ["Operations Analyst"],
        "prerequisites": ["VPN access"],
        "checklist": ["Confirm refund policy limits"],
        "profile_fields": [
            {
                "key": "team_name",
                "label": "Team Name",
                "type": "string",
                "required": True,
                "description": "Used to route escalations.",
            }
        ],
    }
    onboarding.update(onboarding_overrides)
    return {
        "summary": "Process customer refund requests.",
        "trigger": "Customer submits a refund ticket.",
        "actors": ["Operations Analyst"],
        "onboarding": onboarding,
        "steps": [
            {
                "id": "review-ticket",
                "title": "Review Ticket",
                "responsibility": "Inspect order details.",
            }
        ],
    }


class OnboardingValidationTests(unittest.TestCase):
    def test_valid_onboarding_schema_passes(self):
        check_sop_onboarding(_sample_sop()["onboarding"])

    def test_choice_field_requires_choices(self):
        bad = _sample_sop(
            profile_fields=[{"key": "region", "label": "Region", "type": "choice", "required": True}]
        )["onboarding"]
        with self.assertRaises(WorkflowError):
            check_sop_onboarding(bad)

    def test_duplicate_profile_field_keys_rejected(self):
        bad = _sample_sop(
            profile_fields=[
                {"key": "team", "label": "Team", "type": "string"},
                {"key": "team", "label": "Team Again", "type": "string"},
            ]
        )["onboarding"]
        with self.assertRaises(WorkflowError):
            check_sop_onboarding(bad)

    def test_invalid_schema_version_rejected(self):
        with self.assertRaises(WorkflowError):
            check_sop_onboarding(_sample_sop(schema_version=0)["onboarding"])


class OnboardingPromptTests(unittest.TestCase):
    def test_blueprint_and_interview_prompts_include_onboarding(self):
        answers = {
            "name": "refund-workflow",
            "generator": "claude-code",
            "harnesses": ["claude-code"],
            "goal": "Process refunds",
            "steps": "Review, approve",
            "rules": "Receipt required",
            "approvals": "Manager over $500",
        }
        self.assertIn("onboarding:", build_interview_prompt(answers))
        blueprint_prompt = build_sop_blueprint_prompt(answers)
        self.assertIn("onboarding:", blueprint_prompt)
        self.assertIn("`open_questions`, `onboarding`", blueprint_prompt)
        self.assertIn("sop.onboarding.schema_version", build_blueprint_update_prompt("name: test\n", {}))


class OnboardingInstallTests(unittest.TestCase):
    def test_skipped_for_non_sop_workflows(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            with redirect_stdout(StringIO()):
                install_onboarding_files(target, None, dry_run=False)
            self.assertFalse((target / ONBOARDING_SCHEMA_FILE).exists())
            self.assertFalse((target / PROFILE_FILE).exists())

    def test_installs_schema_skill_command_and_profile_for_sop(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            sop = _sample_sop()
            with redirect_stdout(StringIO()):
                install_onboarding_files(target, sop, dry_run=False)

            schema_path = target / ONBOARDING_SCHEMA_FILE
            self.assertTrue(schema_path.is_file())
            schema = yaml.safe_load(schema_path.read_text(encoding="utf-8"))
            self.assertEqual(schema["schema_version"], 1)
            self.assertEqual(schema["profile_fields"][0]["key"], "team_name")

            self.assertTrue((target / CANONICAL_SKILLS / ONBOARDING_SKILL_NAME / "SKILL.md").is_file())
            self.assertTrue((target / CANONICAL_COMMANDS / "onboard.md").is_file())

            profile = json.loads((target / PROFILE_FILE).read_text(encoding="utf-8"))
            self.assertEqual(profile["version"], 1)
            self.assertFalse(profile["onboarding"]["completed"])

    def test_updates_schema_only_when_version_bumps_and_preserves_profile(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            with redirect_stdout(StringIO()):
                install_onboarding_files(target, _sample_sop(schema_version=1), dry_run=False)

            profile_path = target / PROFILE_FILE
            profile_path.write_text(
                json.dumps(
                    {
                        "version": 1,
                        "onboarding": {"completed": True, "schema_version": 1},
                        "context": {"team_name": "Ops"},
                    }
                ),
                encoding="utf-8",
            )
            with redirect_stdout(StringIO()):
                install_onboarding_files(target, _sample_sop(schema_version=2), dry_run=False)

            schema = yaml.safe_load((target / ONBOARDING_SCHEMA_FILE).read_text(encoding="utf-8"))
            self.assertEqual(schema["schema_version"], 2)
            profile = json.loads(profile_path.read_text(encoding="utf-8"))
            self.assertEqual(profile["context"]["team_name"], "Ops")

    def test_reserved_onboarding_names_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            plan = {
                "name": "test-wf",
                "generator": "claude-code",
                "harnesses": ["claude-code"],
                "commands": [{"name": "onboard", "description": "custom onboard"}],
            }
            with self.assertRaises(WorkflowError):
                scaffold(plan, target, dry_run=True)


class OnboardingGateTests(unittest.TestCase):
    def test_gate_matches_agents_and_commands_but_exempts_onboard_and_memory(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            with redirect_stdout(StringIO()):
                install_onboarding_files(target, _sample_sop(schema_version=2), dry_run=False)

            gate = load_onboarding_gate(target)
            self.assertIsNotNone(gate)
            self.assertEqual(len(matching_gates([gate], "agent/analyst")), 1)
            self.assertEqual(len(matching_gates([gate], "command/review")), 1)
            self.assertEqual(matching_gates([gate], "command/onboard"), [])
            self.assertEqual(matching_gates([gate], "command/memory"), [])

            rendered = append_gate_instructions("# Analyst\nDo work.\n", [gate], {})
            self.assertIn("require-onboarding", rendered)
            self.assertIn(".awd-builder/memory/profile.json", rendered)
            self.assertIn('"onboarding.schema_version": 2', rendered)

    def test_optional_mode_installs_files_without_blocking_gate(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            with redirect_stdout(StringIO()):
                install_onboarding_files(target, _sample_sop(required=False), dry_run=False)

            self.assertTrue((target / ONBOARDING_SCHEMA_FILE).is_file())
            self.assertTrue((target / CANONICAL_SKILLS / ONBOARDING_SKILL_NAME / "SKILL.md").is_file())
            self.assertTrue((target / CANONICAL_COMMANDS / "onboard.md").is_file())
            self.assertTrue((target / PROFILE_FILE).is_file())
            self.assertIsNone(load_onboarding_gate(target))

            (target / CANONICAL_AGENTS).mkdir(parents=True, exist_ok=True)
            (target / CANONICAL_AGENTS / "analyst.md").write_text(
                "---\nname: analyst\ndescription: Analyze refunds.\n---\nReview the request.\n",
                encoding="utf-8",
            )
            outputs, _ = build_outputs(target, ["claude-code"])
            analyst = outputs[Path(".claude/agents/analyst.md")].decode("utf-8")
            self.assertNotIn("require-onboarding", analyst)

    def test_invalid_onboarding_schema_fails_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            schema_path = target / ONBOARDING_SCHEMA_FILE
            schema_path.parent.mkdir(parents=True)

            for content in ("[invalid, mapping]", "required: null"):
                with self.subTest(content=content):
                    schema_path.write_text(content, encoding="utf-8")
                    with self.assertRaises(WorkflowError):
                        load_onboarding_gate(target)

            schema_path.write_text("required: true\n", encoding="utf-8")
            with patch.object(Path, "read_text", side_effect=OSError("permission denied")):
                with self.assertRaisesRegex(WorkflowError, "could not read onboarding schema"):
                    load_onboarding_gate(target)

    def test_invalid_yaml_fails_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            schema_path = target / ONBOARDING_SCHEMA_FILE
            schema_path.parent.mkdir(parents=True)
            schema_path.write_text("required: [", encoding="utf-8")

            with self.assertRaisesRegex(WorkflowError, "could not read onboarding schema"):
                load_onboarding_gate(target)

    def test_build_outputs_injects_onboarding_gate_and_exempts_onboard_and_memory(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            with redirect_stdout(StringIO()):
                install_onboarding_files(target, _sample_sop(schema_version=1), dry_run=False)
            (target / CANONICAL_AGENTS).mkdir(parents=True, exist_ok=True)
            (target / CANONICAL_AGENTS / "analyst.md").write_text(
                "---\nname: analyst\ndescription: Analyze refunds.\n---\nReview the request.\n",
                encoding="utf-8",
            )
            (target / CANONICAL_COMMANDS / "memory.md").write_text(
                "---\ndescription: Memory.\n---\nManage memory.\n",
                encoding="utf-8",
            )
            (target / CANONICAL_COMMANDS / "review.md").write_text(
                "---\ndescription: Review.\n---\nReview request.\n",
                encoding="utf-8",
            )

            outputs, _ = build_outputs(target, ["claude-code"])
            analyst = outputs[Path(".claude/agents/analyst.md")].decode("utf-8")
            review = outputs[Path(".claude/commands/review.md")].decode("utf-8")
            onboard = outputs[Path(".claude/commands/onboard.md")].decode("utf-8")
            memory = outputs[Path(".claude/commands/memory.md")].decode("utf-8")

            self.assertIn("require-onboarding", analyst)
            self.assertIn("require-onboarding", review)
            self.assertNotIn("require-onboarding", onboard)
            self.assertNotIn("require-onboarding", memory)


if __name__ == "__main__":
    unittest.main()
