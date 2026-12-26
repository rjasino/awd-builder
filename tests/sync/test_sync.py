import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from awd_builder.core.constants import CANONICAL_AGENTS, CANONICAL_COMMANDS, CANONICAL_SKILLS  # noqa: E402
from awd_builder.core.errors import WorkflowError  # noqa: E402
from awd_builder.sync import component_routes, sync_workflow  # noqa: E402
from awd_builder.sync import run as sync_run


class SyncTests(unittest.TestCase):
    def make_canonical_workflow(self, target):
        agent = target / CANONICAL_AGENTS / "planner.md"
        agent.parent.mkdir(parents=True)
        agent.write_text(
            "---\nname: planner\ndescription: Plans features\nmodel: opencode/test-model\n---\n\nPlan work carefully.\n",
            encoding="utf-8",
        )
        command = target / CANONICAL_COMMANDS / "review.md"
        command.parent.mkdir(parents=True)
        command.write_text(
            "---\nname: review\ndescription: Review changes\n---\n\nReview $ARGUMENTS.\n",
            encoding="utf-8",
        )
        skill = target / CANONICAL_SKILLS / "workflow-memory" / "SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_text(
            "---\nname: workflow-memory\ndescription: Manage private memory\n---\n\nRemember with consent.\n",
            encoding="utf-8",
        )

    def test_sync_creates_native_files_and_best_effort_fallbacks_for_all_harnesses(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_canonical_workflow(target)
            harnesses = ("opencode", "claude-code", "codex", "github-copilot", "pi", "cursor")

            with redirect_stdout(StringIO()):
                sync_workflow(target, harnesses, active_agents_harness="pi")

            expected = (
                ".opencode/agents/planner.md",
                ".claude/agents/planner.md",
                ".codex/agents/planner.toml",
                ".github/agents/planner.agent.md",
                ".cursor/agents/planner.md",
                ".agents/skills/awd-agent-planner/SKILL.md",
                ".claude/skills/workflow-memory/SKILL.md",
                ".cursor/skills/workflow-memory/SKILL.md",
                ".github/prompts/review.prompt.md",
                ".pi/prompts/review.md",
            )
            for relative in expected:
                with self.subTest(path=relative):
                    self.assertTrue((target / relative).is_file())

            codex_agent = (target / ".codex/agents/planner.toml").read_text(encoding="utf-8")
            self.assertIn('name = "planner"', codex_agent)
            self.assertIn('developer_instructions = "Plan work carefully.\\n"', codex_agent)
            self.assertIn(
                "Review $ARGUMENTS.", (target / ".github/prompts/review.prompt.md").read_text(encoding="utf-8")
            )

    def test_antigravity_uses_canonical_agents_and_skills_and_exports_commands_as_skills(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_canonical_workflow(target)
            canonical_agent = target / CANONICAL_AGENTS / "planner.md"
            canonical_agent.write_text(
                "---\nname: planner\ndescription: Plans features\nmodel: pro\n---\n\nPlan work carefully.\n",
                encoding="utf-8",
            )

            with redirect_stdout(StringIO()) as output:
                sync_workflow(target, ["antigravity"])

            command_skill = target / ".agents/skills/awd-command-review/SKILL.md"
            self.assertTrue(command_skill.is_file())
            self.assertIn('name: "awd-command-review"', command_skill.read_text(encoding="utf-8"))
            self.assertIn("Review $ARGUMENTS.", command_skill.read_text(encoding="utf-8"))
            self.assertFalse((target / ".agents/skills/awd-agent-planner").exists())
            self.assertFalse((target / ".antigravity/agents").exists())
            self.assertTrue((target / ".agents/agents/planner.md").is_file())
            self.assertTrue((target / ".agents/skills/workflow-memory/SKILL.md").is_file())
            self.assertIn("does not document command-style placeholder expansion", output.getvalue())

            manifest = json.loads((target / ".awd-builder/sync-manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(
                set(manifest["files"]),
                {
                    ".agents/agents/planner.md",
                    ".agents/skills/workflow-memory/SKILL.md",
                    ".agents/skills/awd-command-review/SKILL.md",
                },
            )

    def test_sync_is_repeatable_and_refuses_to_overwrite_unmanaged_files(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_canonical_workflow(target)
            destination = target / ".claude/agents/planner.md"
            destination.parent.mkdir(parents=True)
            destination.write_text("user-owned", encoding="utf-8")

            with self.assertRaisesRegex(WorkflowError, "unmanaged"):
                sync_workflow(target, ["claude-code"])

            with redirect_stdout(StringIO()):
                sync_workflow(target, ["claude-code"], force=True)
                expected = destination.read_bytes()
                sync_workflow(target, ["claude-code"])
            self.assertEqual(destination.read_bytes(), expected)

            destination.write_text("local edit", encoding="utf-8")
            with self.assertRaisesRegex(WorkflowError, "locally modified"):
                sync_workflow(target, ["claude-code"])

    def test_sync_rejects_symlinked_output_and_parent_paths(self):
        for symlink_parent in (False, True):
            with self.subTest(symlink_parent=symlink_parent), tempfile.TemporaryDirectory() as temp:
                target = Path(temp)
                self.make_canonical_workflow(target)
                with tempfile.TemporaryDirectory() as outside_tmp:
                    outside = Path(outside_tmp)
                    try:
                        if symlink_parent:
                            (target / ".claude").mkdir()
                            (target / ".claude/agents").symlink_to(outside, target_is_directory=True)
                            protected = outside / "planner.md"
                        else:
                            destination_dir = target / ".claude/agents"
                            destination_dir.mkdir(parents=True)
                            protected = outside / "planner.md"
                            protected.write_text("protected", encoding="utf-8")
                            (destination_dir / "planner.md").symlink_to(protected)
                    except (NotImplementedError, OSError) as error:
                        self.skipTest(f"symlinks are unavailable: {error}")
                    with self.assertRaisesRegex(WorkflowError, "symlink"):
                        sync_workflow(target, ["claude-code"], force=True)
                    if protected.exists():
                        self.assertEqual(protected.read_text(encoding="utf-8"), "protected")

    def test_reset_removes_only_manifest_outputs_then_syncs_current_harnesses(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_canonical_workflow(target)
            with redirect_stdout(StringIO()):
                sync_workflow(target, ["claude-code", "cursor"])

            edited_output = target / ".claude/agents/planner.md"
            edited_output.write_text("edited by harness", encoding="utf-8")
            unrelated = target / ".claude/settings.json"
            unrelated.write_text('{"theme":"dark"}\n', encoding="utf-8")
            override = target / ".awd-builder/overrides/claude-code/agents/planner.yaml"
            override.parent.mkdir(parents=True)
            override.write_text("model: sonnet\n", encoding="utf-8")

            with redirect_stdout(StringIO()):
                sync_workflow(target, ["opencode"], reset=True)

            self.assertFalse((target / ".claude/agents/planner.md").exists())
            self.assertFalse((target / ".cursor/agents/planner.md").exists())
            self.assertTrue((target / ".opencode/agents/planner.md").is_file())
            self.assertTrue((target / ".opencode/commands/review.md").is_file())
            self.assertTrue(unrelated.is_file())
            self.assertTrue(override.is_file())
            self.assertTrue((target / CANONICAL_AGENTS / "planner.md").is_file())

            manifest = json.loads((target / ".awd-builder/sync-manifest.json").read_text(encoding="utf-8"))
            self.assertTrue(manifest["files"])
            self.assertFalse(any(path.startswith((".claude/", ".cursor/")) for path in manifest["files"]))

    def test_reset_dry_run_lists_manifest_outputs_without_removing_them(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_canonical_workflow(target)
            with redirect_stdout(StringIO()):
                sync_workflow(target, ["claude-code"])

            managed = target / ".claude/agents/planner.md"
            (target / "workflow-plan.yaml").write_text(
                "name: sample\ngenerator: claude-code\nharnesses: [claude-code]\n",
                encoding="utf-8",
            )
            args = type(
                "Args",
                (),
                {
                    "path": str(target),
                    "plan": "workflow-plan.yaml",
                    "force": False,
                    "dry_run": True,
                    "reset": True,
                },
            )()
            output = StringIO()

            with redirect_stdout(output):
                self.assertEqual(sync_run(args), 0)

            self.assertIn(".claude/agents/planner.md", output.getvalue())
            self.assertTrue(managed.is_file())

    def test_reset_checks_unmanaged_conflicts_before_removing_managed_outputs(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_canonical_workflow(target)
            with redirect_stdout(StringIO()):
                sync_workflow(target, ["claude-code"])

            managed = target / ".claude/agents/planner.md"
            unmanaged = target / ".opencode/agents/planner.md"
            unmanaged.parent.mkdir(parents=True)
            unmanaged.write_text("user-owned", encoding="utf-8")

            with self.assertRaisesRegex(WorkflowError, "unmanaged"):
                sync_workflow(target, ["opencode"], reset=True)

            self.assertTrue(managed.is_file())
            self.assertEqual(unmanaged.read_text(encoding="utf-8"), "user-owned")

    def test_reset_rejects_manifest_path_traversal(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_canonical_workflow(target)
            manifest = target / ".awd-builder/sync-manifest.json"
            manifest.parent.mkdir(parents=True, exist_ok=True)
            manifest.write_text('{"version":1,"files":{"../outside":"hash"}}\n', encoding="utf-8")

            with self.assertRaisesRegex(WorkflowError, "invalid sync manifest output path"):
                sync_workflow(target, ["claude-code"], reset=True)

    def test_agent_overrides_add_harness_metadata_without_owning_instructions(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_canonical_workflow(target)
            override = target / ".awd-builder/overrides/opencode/agents/planner.yaml"
            override.parent.mkdir(parents=True)
            override.write_text(
                "mode: primary\n"
                "permissions:\n"
                "  - action: edit\n"
                '    resource: "*"\n'
                "    effect: deny\n"
                "steps: 8\n"
                "hidden: true\n"
                'color: "#ff6b6b"\n',
                encoding="utf-8",
            )

            with redirect_stdout(StringIO()):
                sync_workflow(target, ["opencode"])

            destination = target / ".opencode/agents/planner.md"
            first_output = destination.read_text(encoding="utf-8")
            self.assertIn('model: "opencode/test-model"', first_output)
            self.assertIn('mode: "primary"', first_output)
            self.assertIn(
                'permissions: [{"action": "edit", "resource": "*", "effect": "deny"}]',
                first_output,
            )
            self.assertIn("steps: 8", first_output)
            self.assertIn("hidden: true", first_output)
            self.assertIn('color: "#ff6b6b"', first_output)
            self.assertIn("Plan work carefully.", first_output)

            canonical = target / CANONICAL_AGENTS / "planner.md"
            canonical.write_text(
                canonical.read_text(encoding="utf-8").replace(
                    "Plan work carefully.", "Plan work carefully and verify."
                ),
                encoding="utf-8",
            )
            with redirect_stdout(StringIO()):
                sync_workflow(target, ["opencode"])

            updated_output = destination.read_text(encoding="utf-8")
            self.assertIn('mode: "primary"', updated_output)
            self.assertIn("Plan work carefully and verify.", updated_output)

    def test_opencode_overrides_reject_v1_fields_and_model(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_canonical_workflow(target)
            override = target / ".awd-builder/overrides/opencode/agents/planner.yaml"
            override.parent.mkdir(parents=True)

            for content, message in (
                ("temperature: 0.2\n", "deprecated OpenCode V1 fields"),
                ("tools:\n  write: true\n", "deprecated OpenCode V1 fields"),
                ("model: opencode/custom-model\n", "workflow-plan.yaml"),
                ("system: replace instructions\n", "unsupported OpenCode V2 fields"),
                ("unknown: value\n", "unsupported OpenCode V2 fields"),
            ):
                with self.subTest(content=content):
                    override.write_text(content, encoding="utf-8")
                    with self.assertRaisesRegex(WorkflowError, message):
                        sync_workflow(target, ["opencode"])

    def test_opencode_agent_model_must_use_provider_model_format(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_canonical_workflow(target)
            canonical = target / CANONICAL_AGENTS / "planner.md"
            canonical.write_text(
                canonical.read_text(encoding="utf-8").replace("opencode/test-model", "sonnet"),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(WorkflowError, "provider/model"):
                sync_workflow(target, ["opencode"])

    def test_codex_overrides_are_toml_fields_but_cannot_replace_instructions(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_canonical_workflow(target)
            override = target / ".awd-builder/overrides/codex/agents/planner.yaml"
            override.parent.mkdir(parents=True)
            override.write_text(
                'sandbox_mode: workspace-write\napproval_policy: "never"\nfeatures: [one, two]\n',
                encoding="utf-8",
            )

            with redirect_stdout(StringIO()):
                sync_workflow(target, ["codex"])
            output = (target / ".codex/agents/planner.toml").read_text(encoding="utf-8")
            self.assertIn('sandbox_mode = "workspace-write"', output)
            self.assertIn('approval_policy = "never"', output)
            self.assertIn('features = ["one", "two"]', output)
            self.assertIn('developer_instructions = "Plan work carefully.\\n"', output)

            override.write_text("developer_instructions: Replace canonical instructions\n", encoding="utf-8")
            with self.assertRaisesRegex(WorkflowError, "developer_instructions"):
                sync_workflow(target, ["codex"])

    def test_antigravity_overrides_apply_to_synced_agents_and_validate_fields(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_canonical_workflow(target)
            override = target / ".awd-builder/overrides/antigravity/agents/planner.yaml"
            override.parent.mkdir(parents=True)
            override.write_text(
                "mainAgent: true\n"
                "subagent: true\n"
                "model: flash\n"
                "commandExecutionPolicy: sandbox\n"
                "tools:\n"
                "  - view_file\n"
                "  - grep_search\n",
                encoding="utf-8",
            )

            with redirect_stdout(StringIO()):
                sync_workflow(target, ["antigravity"])

            synced = (target / ".agents/agents/planner.md").read_text(encoding="utf-8")
            self.assertIn("mainAgent: true", synced)
            self.assertIn("subagent: true", synced)
            self.assertIn('model: "flash"', synced)
            self.assertIn('commandExecutionPolicy: "sandbox"', synced)
            self.assertIn('tools: ["view_file", "grep_search"]', synced)
            self.assertIn("Plan work carefully.", synced)

            canonical = (target / CANONICAL_AGENTS / "planner.md").read_text(encoding="utf-8")
            self.assertNotIn("commandExecutionPolicy", canonical)

            for bad_content, message in (
                ("unknown_field: true\n", "unsupported Antigravity fields"),
                ("model: invalid-tier\n", "inherit, flash, pro"),
                ("commandExecutionPolicy: yolo\n", "commandExecutionPolicy"),
                ('subagent: "yes"\n', "boolean"),
                ("tools: view_file\n", "list of strings"),
            ):
                with self.subTest(bad_content=bad_content):
                    override.write_text(bad_content, encoding="utf-8")
                    with self.assertRaisesRegex(WorkflowError, message):
                        sync_workflow(target, ["antigravity"])

    def test_switch_command_updates_state_and_replaces_agents_dir_outputs(self):
        from awd_builder.cli import main as cli_main

        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_canonical_workflow(target)
            (target / CANONICAL_AGENTS / "planner.md").write_text(
                "---\nname: planner\ndescription: Plans features\n---\n\nPlan work carefully.\n",
                encoding="utf-8",
            )
            (target / "workflow-plan.yaml").write_text(
                "name: sample\ngenerator: codex\nharnesses: [antigravity, pi]\n",
                encoding="utf-8",
            )

            with redirect_stdout(StringIO()):
                self.assertEqual(cli_main(["switch", "antigravity", str(target)]), 0)

            self.assertTrue((target / ".agents/agents/planner.md").is_file())
            self.assertTrue((target / ".agents/skills/awd-command-review/SKILL.md").is_file())
            self.assertFalse((target / ".agents/skills/awd-agent-planner/SKILL.md").exists())
            state = json.loads((target / ".awd-builder/state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["active_harness"], "antigravity")
            self.assertIn("/.awd-builder/state.json", (target / ".gitignore").read_text(encoding="utf-8"))

            with redirect_stdout(StringIO()):
                self.assertEqual(cli_main(["switch", "pi", str(target)]), 0)

            self.assertFalse((target / ".agents/agents/planner.md").exists())
            self.assertFalse((target / ".agents/skills/awd-command-review/SKILL.md").exists())
            self.assertTrue((target / ".agents/skills/awd-agent-planner/SKILL.md").is_file())
            self.assertTrue((target / ".pi/prompts/review.md").is_file())
            state = json.loads((target / ".awd-builder/state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["active_harness"], "pi")

    def test_legacy_agents_project_migrates_to_canonical_and_syncs_cleanly(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            (target / ".agents/agents").mkdir(parents=True)
            (target / ".agents/agents/planner.md").write_text(
                "---\nname: planner\ndescription: Plans features\n---\n\nPlan work carefully.\n",
                encoding="utf-8",
            )
            (target / ".agents/skills/custom-skill").mkdir(parents=True)
            (target / ".agents/skills/custom-skill/SKILL.md").write_text(
                "---\nname: custom-skill\ndescription: Custom\n---\n\nDo custom.\n",
                encoding="utf-8",
            )
            (target / ".agents/skills/awd-command-old").mkdir(parents=True)
            (target / ".agents/skills/awd-command-old/SKILL.md").write_text("old", encoding="utf-8")
            (target / ".agents/skills/spec-kit").mkdir(parents=True)
            (target / ".agents/skills/spec-kit/SKILL.md").write_text("speckit", encoding="utf-8")
            (target / ".agents/skills/speckit-clarify").mkdir(parents=True)
            (target / ".agents/skills/speckit-clarify/SKILL.md").write_text("clarify", encoding="utf-8")
            (target / ".agents/skills/eval-creator").mkdir(parents=True)
            (target / ".agents/skills/eval-creator/SKILL.md").write_text("eval", encoding="utf-8")

            exclusions = ("skill/spec-kit", "skill/speckit-*", "skill/eval-creator")
            with redirect_stdout(StringIO()):
                sync_workflow(target, ["antigravity"], exclusions=exclusions)

            self.assertTrue((target / ".awd-builder/canonical/agents/planner.md").is_file())
            self.assertTrue((target / ".awd-builder/canonical/skills/custom-skill/SKILL.md").is_file())
            self.assertFalse((target / ".awd-builder/canonical/skills/awd-command-old").exists())
            self.assertFalse((target / ".awd-builder/canonical/skills/spec-kit").exists())
            self.assertFalse((target / ".awd-builder/canonical/skills/speckit-clarify").exists())
            self.assertFalse((target / ".awd-builder/canonical/skills/eval-creator").exists())
            self.assertTrue((target / ".agents/agents/planner.md").is_file())

            with redirect_stdout(StringIO()):
                sync_workflow(target, ["antigravity"], reset=True, exclusions=exclusions)
            self.assertTrue((target / ".agents/skills/spec-kit/SKILL.md").is_file())
            self.assertTrue((target / ".agents/skills/speckit-clarify/SKILL.md").is_file())
            self.assertTrue((target / ".agents/skills/eval-creator/SKILL.md").is_file())

    def test_legacy_agents_migration_uses_denylist_not_hardcoded_names(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            (target / ".agents/agents").mkdir(parents=True)
            (target / ".agents/agents/draft-agent.md").write_text(
                "---\nname: draft-agent\ndescription: Draft\n---\n\nDraft.\n",
                encoding="utf-8",
            )
            (target / ".agents/commands").mkdir(parents=True)
            (target / ".agents/commands/internal.md").write_text(
                "---\nname: internal\ndescription: Internal\n---\n\nInternal.\n",
                encoding="utf-8",
            )
            (target / ".agents/skills/skill-creator").mkdir(parents=True)
            (target / ".agents/skills/skill-creator/SKILL.md").write_text(
                "---\nname: skill-creator\ndescription: Creator\n---\n\nCreate.\n",
                encoding="utf-8",
            )
            (target / ".agents/skills/frontend-design").mkdir(parents=True)
            (target / ".agents/skills/frontend-design/SKILL.md").write_text(
                "---\nname: frontend-design\ndescription: Design\n---\n\nDesign.\n",
                encoding="utf-8",
            )

            with redirect_stdout(StringIO()):
                sync_workflow(
                    target,
                    ["claude-code"],
                    exclusions=("agent/draft-*", "command/internal", "skill/frontend-design"),
                )

            # Previously hardcoded skill-creator is migrated when not in sync.exclude.
            self.assertTrue((target / ".awd-builder/canonical/skills/skill-creator/SKILL.md").is_file())
            self.assertTrue((target / ".claude/skills/skill-creator/SKILL.md").is_file())
            # Components matching sync.exclude are neither migrated nor synced.
            self.assertFalse((target / ".awd-builder/canonical/agents/draft-agent.md").exists())
            self.assertFalse((target / ".awd-builder/canonical/commands/internal.md").exists())
            self.assertFalse((target / ".awd-builder/canonical/skills/frontend-design").exists())
            self.assertFalse((target / ".claude/skills/frontend-design").exists())

    def test_sync_exclude_omits_matching_agents_skills_and_commands(self):
        from awd_builder.cli import main as cli_main

        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_canonical_workflow(target)
            (target / CANONICAL_AGENTS / "draft-agent.md").write_text(
                "---\nname: draft-agent\ndescription: Draft\n---\n\nDraft body.\n",
                encoding="utf-8",
            )
            (target / CANONICAL_SKILLS / "speckit-clarify" / "scripts").mkdir(parents=True)
            (target / CANONICAL_SKILLS / "speckit-clarify" / "SKILL.md").write_text(
                "---\nname: speckit-clarify\ndescription: Clarify\n---\n\nClarify body.\n",
                encoding="utf-8",
            )
            (target / CANONICAL_SKILLS / "speckit-clarify" / "scripts" / "helper.py").write_text(
                "print('helper')\n",
                encoding="utf-8",
            )
            (target / CANONICAL_COMMANDS / "internal.md").write_text(
                "---\nname: internal\ndescription: Internal command\n---\n\nInternal body.\n",
                encoding="utf-8",
            )
            (target / "workflow-plan.yaml").write_text(
                "name: sample\n"
                "generator: claude-code\n"
                "harnesses: [claude-code, codex]\n"
                "external_skills: []\n"
                "sync:\n"
                "  exclude:\n"
                "    - agent/draft-*\n"
                "    - skill/speckit-*\n"
                "    - command/internal\n",
                encoding="utf-8",
            )

            dry_out = StringIO()
            with redirect_stdout(dry_out):
                self.assertEqual(cli_main(["sync", str(target), "--dry-run"]), 0)
            self.assertNotIn("awd-command-internal", dry_out.getvalue())

            with redirect_stdout(StringIO()):
                self.assertEqual(cli_main(["sync", str(target)]), 0)

            self.assertTrue((target / ".claude/agents/planner.md").is_file())
            self.assertTrue((target / ".claude/skills/workflow-memory/SKILL.md").is_file())
            self.assertTrue((target / ".claude/commands/review.md").is_file())
            self.assertFalse((target / ".claude/agents/draft-agent.md").exists())
            self.assertFalse((target / ".codex/agents/draft-agent.toml").exists())
            self.assertFalse((target / ".claude/skills/speckit-clarify").exists())
            self.assertFalse((target / ".agents/skills/speckit-clarify").exists())
            self.assertFalse((target / ".claude/commands/internal.md").exists())
            self.assertFalse((target / ".agents/skills/awd-command-internal").exists())

            # Adding an existing synced component to sync.exclude + --reset removes its synced copy.
            (target / "workflow-plan.yaml").write_text(
                "name: sample\n"
                "generator: claude-code\n"
                "harnesses: [claude-code, codex]\n"
                "external_skills: []\n"
                "sync:\n"
                "  exclude:\n"
                "    - agent/draft-*\n"
                "    - skill/speckit-*\n"
                "    - command/internal\n"
                "    - skill/workflow-memory\n",
                encoding="utf-8",
            )
            with redirect_stdout(StringIO()):
                self.assertEqual(cli_main(["sync", str(target), "--reset"]), 0)
            self.assertFalse((target / ".claude/skills/workflow-memory/SKILL.md").exists())
            self.assertFalse((target / ".agents/skills/workflow-memory/SKILL.md").exists())

    def test_switch_respects_sync_exclude(self):
        from awd_builder.cli import main as cli_main

        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_canonical_workflow(target)
            (target / "workflow-plan.yaml").write_text(
                "name: sample\n"
                "generator: codex\n"
                "harnesses: [antigravity, pi]\n"
                "sync:\n"
                "  exclude:\n"
                "    - command/review\n",
                encoding="utf-8",
            )

            with redirect_stdout(StringIO()):
                self.assertEqual(cli_main(["switch", "antigravity", str(target)]), 0)
            self.assertFalse((target / ".agents/skills/awd-command-review").exists())

            with redirect_stdout(StringIO()):
                self.assertEqual(cli_main(["switch", "pi", str(target)]), 0)
            self.assertFalse((target / ".pi/prompts/review.md").exists())

    def test_sync_creates_missing_plan_folders_and_excludes_helper_skills_by_default(self):
        from awd_builder.cli import main as cli_main

        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_canonical_workflow(target)
            for skill_name in ("eval-creator", "skill-creator", "command-creator"):
                skill_dir = target / CANONICAL_SKILLS / skill_name
                skill_dir.mkdir(parents=True, exist_ok=True)
                (skill_dir / "SKILL.md").write_text(
                    f"---\nname: {skill_name}\ndescription: Helper {skill_name}\n---\n\nBody.\n",
                    encoding="utf-8",
                )
            (target / "workflow-plan.yaml").write_text(
                "name: sample\n"
                "generator: claude-code\n"
                "harnesses: [claude-code]\n"
                "folders:\n"
                "  - inputs\n"
                "  - reports/weekly\n",
                encoding="utf-8",
            )

            dry_out = StringIO()
            with (
                patch("awd_builder.sync.engine.find_executable", return_value="npx"),
                patch("awd_builder.sync.engine.run_checked") as run_checked,
                redirect_stdout(dry_out),
            ):
                self.assertEqual(cli_main(["sync", str(target), "--dry-run"]), 0)
            self.assertIn("Would create folder: inputs", dry_out.getvalue())
            self.assertIn("Would create folder: reports/weekly", dry_out.getvalue())
            self.assertFalse((target / "inputs").exists())
            run_checked.assert_not_called()

            with (
                patch("awd_builder.sync.engine.find_executable", return_value="npx"),
                patch("awd_builder.sync.engine.run_checked"),
                redirect_stdout(StringIO()),
                redirect_stderr(StringIO()),
            ):
                self.assertEqual(cli_main(["sync", str(target)]), 0)
            self.assertTrue((target / "inputs").is_dir())
            self.assertTrue((target / "reports/weekly").is_dir())
            self.assertTrue((target / ".claude/skills/workflow-memory/SKILL.md").is_file())
            self.assertFalse((target / ".claude/skills/eval-creator").exists())
            self.assertFalse((target / ".claude/skills/skill-creator").exists())
            self.assertFalse((target / ".claude/skills/command-creator").exists())

    def test_sync_installs_external_skills_across_harnesses_and_deduplicates(self):
        from awd_builder.cli import main as cli_main

        def fake_npx_install(args, cwd):
            skill_name = args[args.index("--skill") + 1]
            # Simulate npx installing into .agents/skills/<skill> in staging cwd
            dst = Path(cwd) / ".agents/skills" / skill_name
            dst.mkdir(parents=True, exist_ok=True)
            (dst / "SKILL.md").write_text(f"---\nname: {skill_name}\ndescription: External\n---\n", encoding="utf-8")

        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_canonical_workflow(target)
            (target / "workflow-plan.yaml").write_text(
                "name: sample\n"
                "generator: claude-code\n"
                "harnesses: [claude-code, codex, antigravity, cursor]\n"
                "external_skills:\n"
                "  - repo: anthropics/skills\n"
                "    skill: skill-creator\n"
                "  - repo: softaworks/agent-toolkit\n"
                "    skill: command-creator\n"
                "  - repo: example/repo\n"
                "    skill: excluded-helper\n"
                "sync:\n"
                "  exclude:\n"
                "    - skill/excluded-helper\n",
                encoding="utf-8",
            )

            dry_out = StringIO()
            with (
                patch("awd_builder.sync.engine.find_executable") as find_executable,
                patch("awd_builder.sync.engine.run_checked") as run_checked,
                redirect_stdout(dry_out),
            ):
                self.assertEqual(cli_main(["sync", str(target), "--dry-run"]), 0)
            self.assertIn("skill-creator", dry_out.getvalue())
            self.assertIn("command-creator", dry_out.getvalue())
            self.assertNotIn("excluded-helper", dry_out.getvalue())
            find_executable.assert_not_called()
            run_checked.assert_not_called()
            self.assertFalse((target / ".awd-builder/external-skills-manifest.json").exists())

            with (
                patch("awd_builder.sync.engine.find_executable", return_value="npx") as find_executable,
                patch("awd_builder.sync.engine.run_checked", side_effect=fake_npx_install) as run_checked,
                redirect_stdout(StringIO()),
            ):
                self.assertEqual(cli_main(["sync", str(target)]), 0)

            # Each missing skill is fetched at most once despite 4 harnesses (3 unique dirs).
            self.assertEqual(run_checked.call_count, 2)
            for skill_dir in (".claude/skills", ".agents/skills", ".cursor/skills"):
                for skill_name in ("skill-creator", "command-creator"):
                    self.assertTrue((target / skill_dir / skill_name / "SKILL.md").is_file())
                self.assertFalse((target / skill_dir / "excluded-helper").exists())

            manifest = json.loads(
                (target / ".awd-builder/external-skills-manifest.json").read_text(encoding="utf-8")
            )
            self.assertEqual(manifest["version"], 1)
            self.assertEqual(
                manifest["skills"]["skill-creator"],
                [".agents/skills/skill-creator", ".claude/skills/skill-creator", ".cursor/skills/skill-creator"],
            )

            # Idempotent re-run performs zero downloads.
            with (
                patch("awd_builder.sync.engine.find_executable") as find_executable,
                patch("awd_builder.sync.engine.run_checked") as run_checked,
                redirect_stdout(StringIO()),
            ):
                self.assertEqual(cli_main(["sync", str(target)]), 0)
            find_executable.assert_not_called()
            run_checked.assert_not_called()

    def test_sync_uninstalls_removed_and_excluded_external_skills_safely(self):
        from awd_builder.cli import main as cli_main

        def fake_npx_install(args, cwd):
            skill_name = args[args.index("--skill") + 1]
            dst = Path(cwd) / ".agents/skills" / skill_name
            dst.mkdir(parents=True, exist_ok=True)
            (dst / "SKILL.md").write_text(f"---\nname: {skill_name}\ndescription: External\n---\n", encoding="utf-8")

        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_canonical_workflow(target)
            plan_file = target / "workflow-plan.yaml"
            plan_file.write_text(
                "name: sample\n"
                "generator: claude-code\n"
                "harnesses: [claude-code, codex]\n"
                "external_skills:\n"
                "  - repo: anthropics/skills\n"
                "    skill: skill-creator\n"
                "  - repo: softaworks/agent-toolkit\n"
                "    skill: command-creator\n",
                encoding="utf-8",
            )
            # Pre-existing unmanaged skill directory must never be deleted.
            unmanaged = target / ".claude/skills/user-custom"
            unmanaged.mkdir(parents=True)
            (unmanaged / "SKILL.md").write_text("user owned", encoding="utf-8")

            with (
                patch("awd_builder.sync.engine.find_executable", return_value="npx"),
                patch("awd_builder.sync.engine.run_checked", side_effect=fake_npx_install),
                redirect_stdout(StringIO()),
            ):
                self.assertEqual(cli_main(["sync", str(target)]), 0)

            # Remove command-creator, exclude skill-creator, and drop codex harness.
            plan_file.write_text(
                "name: sample\n"
                "generator: claude-code\n"
                "harnesses: [claude-code]\n"
                "external_skills:\n"
                "  - repo: anthropics/skills\n"
                "    skill: skill-creator\n"
                "sync:\n"
                "  exclude:\n"
                "    - skill/skill-creator\n",
                encoding="utf-8",
            )

            dry_out = StringIO()
            with redirect_stdout(dry_out):
                self.assertEqual(cli_main(["sync", str(target), "--dry-run"]), 0)
            self.assertIn("would remove", dry_out.getvalue())
            self.assertTrue((target / ".claude/skills/command-creator").is_dir())
            self.assertTrue((target / ".agents/skills/skill-creator").is_dir())

            with redirect_stdout(StringIO()):
                self.assertEqual(cli_main(["sync", str(target)]), 0)
            self.assertFalse((target / ".claude/skills/command-creator").exists())
            self.assertFalse((target / ".agents/skills/command-creator").exists())
            self.assertFalse((target / ".claude/skills/skill-creator").exists())
            self.assertFalse((target / ".agents/skills/skill-creator").exists())
            self.assertTrue((unmanaged / "SKILL.md").is_file())
            manifest = json.loads(
                (target / ".awd-builder/external-skills-manifest.json").read_text(encoding="utf-8")
            )
            self.assertEqual(manifest["skills"], {})

    def test_sync_warns_and_continues_when_npx_missing_or_fails(self):
        from awd_builder.cli import main as cli_main

        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_canonical_workflow(target)
            (target / "workflow-plan.yaml").write_text(
                "name: sample\n"
                "generator: claude-code\n"
                "harnesses: [claude-code]\n"
                "external_skills:\n"
                "  - repo: anthropics/skills\n"
                "    skill: skill-creator\n",
                encoding="utf-8",
            )

            err = StringIO()
            with (
                patch("awd_builder.sync.engine.find_executable", side_effect=WorkflowError("npx not found")),
                redirect_stdout(StringIO()),
                redirect_stderr(err),
            ):
                self.assertEqual(cli_main(["sync", str(target)]), 0)
            self.assertIn("warning:", err.getvalue().lower())
            self.assertTrue((target / ".claude/agents/planner.md").is_file())
            self.assertFalse((target / ".awd-builder/external-skills-manifest.json").exists())

            err_fail = StringIO()
            with (
                patch("awd_builder.sync.engine.find_executable", return_value="npx"),
                patch("awd_builder.sync.engine.run_checked", side_effect=WorkflowError("offline")),
                redirect_stdout(StringIO()),
                redirect_stderr(err_fail),
            ):
                self.assertEqual(cli_main(["sync", str(target)]), 0)
            self.assertIn("warning:", err_fail.getvalue().lower())
            self.assertFalse((target / ".claude/skills/skill-creator").exists())
            self.assertFalse((target / ".awd-builder/external-skills-manifest.json").exists())

    def test_external_skill_install_rejects_staged_symlinks(self):
        from awd_builder.sync.engine import ensure_external_skills

        def fake_npx_install(args, cwd):
            staged = Path(cwd) / ".agents/skills/skill-creator"
            staged.mkdir(parents=True)
            (staged / "SKILL.md").symlink_to(outside_file)

        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            outside_file = target / "private.txt"
            outside_file.write_text("private data", encoding="utf-8")
            plan = {
                "generator": "claude-code",
                "external_skills": [{"repo": "anthropics/skills", "skill": "skill-creator"}],
            }

            with (
                patch("awd_builder.sync.engine.find_executable", return_value="npx"),
                patch("awd_builder.sync.engine.run_checked", side_effect=fake_npx_install),
                redirect_stdout(StringIO()),
            ):
                self.assertEqual(ensure_external_skills(target, plan), [])

            self.assertFalse((target / ".claude/skills/skill-creator").exists())
            self.assertFalse((target / ".awd-builder/external-skills-manifest.json").exists())
            self.assertEqual(outside_file.read_text(encoding="utf-8"), "private data")

    def test_external_skills_manifest_is_replaced_atomically(self):
        from awd_builder.sync.engine import _save_external_skills_manifest

        with tempfile.TemporaryDirectory() as temp:
            manifest = Path(temp) / "external-skills-manifest.json"
            manifest.write_text("previous manifest\n", encoding="utf-8")

            with (
                patch("awd_builder.sync.engine.os.replace", side_effect=OSError("replace failed")),
                self.assertRaises(WorkflowError),
            ):
                _save_external_skills_manifest(manifest, {"skill-creator": [".claude/skills/skill-creator"]})

            self.assertEqual(manifest.read_text(encoding="utf-8"), "previous manifest\n")
            self.assertEqual(list(manifest.parent.iterdir()), [manifest])

            _save_external_skills_manifest(manifest, {"skill-creator": [".claude/skills/skill-creator"]})
            self.assertEqual(json.loads(manifest.read_text(encoding="utf-8"))["version"], 1)

    def test_strict_external_skill_install_tracks_paths_after_partial_copy(self):
        import shutil

        from awd_builder.sync.engine import ensure_external_skills

        original_copytree = shutil.copytree

        def fake_npx_install(args, cwd):
            staged = Path(cwd) / ".agents/skills/skill-creator"
            staged.mkdir(parents=True)
            (staged / "SKILL.md").write_text("external", encoding="utf-8")

        copy_count = 0

        def fail_second_copy(source, destination, *args, **kwargs):
            nonlocal copy_count
            copy_count += 1
            if copy_count == 2:
                Path(destination).mkdir(parents=True)
                (Path(destination) / "partial.txt").write_text("partial", encoding="utf-8")
                raise OSError("copy failed")
            return original_copytree(source, destination, *args, **kwargs)

        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            plan = {
                "generator": "claude-code",
                "external_skills": [{"repo": "anthropics/skills", "skill": "skill-creator"}],
            }
            with (
                patch("awd_builder.sync.engine.find_executable", return_value="npx"),
                patch("awd_builder.sync.engine.run_checked", side_effect=fake_npx_install),
                patch("awd_builder.sync.engine.shutil.copytree", side_effect=fail_second_copy),
                self.assertRaises(WorkflowError),
                redirect_stdout(StringIO()),
            ):
                ensure_external_skills(target, plan, harnesses=["claude-code", "codex"], strict=True)

            manifest = json.loads(
                (target / ".awd-builder/external-skills-manifest.json").read_text(encoding="utf-8")
            )
            self.assertEqual(
                manifest["skills"]["skill-creator"],
                [".agents/skills/skill-creator", ".claude/skills/skill-creator"],
            )
            self.assertTrue((target / ".claude/skills/skill-creator/SKILL.md").is_file())
            self.assertTrue((target / ".agents/skills/skill-creator/partial.txt").is_file())

    def test_component_routes_yields_stem_and_frontmatter_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            agent = target / "planner-file.md"
            agent.write_text("---\nname: planner\ndescription: Plans\n---\n\nBody.\n", encoding="utf-8")
            self.assertEqual(list(component_routes("agent", agent)), ["agent/planner-file", "agent/planner"])

            same = target / "reviewer.md"
            same.write_text("---\nname: reviewer\ndescription: Reviews\n---\n\nBody.\n", encoding="utf-8")
            self.assertEqual(list(component_routes("command", same)), ["command/reviewer"])

            skill_dir = target / "my-skill"
            skill_dir.mkdir()
            skill_file = skill_dir / "SKILL.md"
            skill_file.write_text("---\nname: my-skill\ndescription: Skill\n---\n\nBody.\n", encoding="utf-8")
            self.assertEqual(list(component_routes("skill", skill_file)), ["skill/my-skill"])


if __name__ == "__main__":
    unittest.main()
