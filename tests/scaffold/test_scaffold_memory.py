import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from awd_builder.core.constants import (  # noqa: E402
    CANONICAL_AGENTS,
    CANONICAL_COMMANDS,
    CANONICAL_SKILLS,
    MEMORY_FILE,
    MEMORY_GITIGNORE,
    MEMORY_SKILL_NAME,
    TOOLS,
)
from awd_builder.core.errors import WorkflowError  # noqa: E402
from awd_builder.scaffold import (  # noqa: E402
    build_prompt,
    ensure_gitignore,
    install_memory_files,
    scaffold,
)


class MemoryScaffoldTests(unittest.TestCase):
    def test_installs_memory_in_canonical_agents_directories(self):
        for tool_name in ("claude-code", "opencode"):
            with self.subTest(tool=tool_name), tempfile.TemporaryDirectory() as temp:
                target = Path(temp)
                (target / ".gitignore").write_text("build/\n", encoding="utf-8")

                with redirect_stdout(StringIO()):
                    install_memory_files(target, TOOLS[tool_name], dry_run=False)

                self.assertTrue((target / CANONICAL_SKILLS / MEMORY_SKILL_NAME / "SKILL.md").is_file())
                self.assertTrue((target / CANONICAL_COMMANDS / "memory.md").is_file())
                self.assertEqual(
                    json.loads((target / MEMORY_FILE).read_text(encoding="utf-8")),
                    {"version": 1, "memories": []},
                )
                ignore_text = (target / ".gitignore").read_text(encoding="utf-8")
                self.assertIn("build/", ignore_text)
                self.assertIn(MEMORY_GITIGNORE, ignore_text)

    def test_re_run_preserves_user_memory_and_customized_builtin_files(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            with redirect_stdout(StringIO()):
                install_memory_files(target, TOOLS["claude-code"], dry_run=False)

            memory_file = target / MEMORY_FILE
            memory_file.write_text('{"version": 1, "memories": [{"id": "keep-me"}]}', encoding="utf-8")
            skill_file = target / CANONICAL_SKILLS / MEMORY_SKILL_NAME / "SKILL.md"
            skill_file.write_text("customized skill", encoding="utf-8")
            command_file = target / CANONICAL_COMMANDS / "memory.md"
            command_file.write_text("customized command", encoding="utf-8")

            with redirect_stdout(StringIO()):
                install_memory_files(target, TOOLS["claude-code"], dry_run=False)

            self.assertIn("keep-me", memory_file.read_text(encoding="utf-8"))
            self.assertEqual(skill_file.read_text(encoding="utf-8"), "customized skill")
            self.assertEqual(command_file.read_text(encoding="utf-8"), "customized command")
            self.assertEqual((target / ".gitignore").read_text(encoding="utf-8").count(MEMORY_GITIGNORE), 1)

    def test_gitignore_is_added_without_replacing_existing_rules_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            ignore = target / ".gitignore"
            ignore.write_text("# keep me\n*.log", encoding="utf-8")

            self.assertTrue(ensure_gitignore(target))
            result = ignore.read_text(encoding="utf-8")
            self.assertIn("# keep me\n*.log", result)
            self.assertIn(f"{MEMORY_GITIGNORE}\n", result)
            self.assertIn("/.awd-builder/state.json\n", result)
            self.assertIn("/.awd-builder/runs/\n", result)
            self.assertIn("/.awd-builder/sync-manifest.json\n", result)
            self.assertIn("/.awd-builder/external-skills-manifest.json\n", result)
            for rule in (
                "/.agents/",
                "/.claude/",
                "/.codex/",
                "/.opencode/",
                "/.cursor/",
                "/.pi/",
                "/.github/agents/",
                "/.github/prompts/",
            ):
                self.assertIn(f"{rule}\n", result)
            self.assertFalse(ensure_gitignore(target))

    def test_dry_run_does_not_create_memory_files_or_gitignore(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            with redirect_stdout(StringIO()) as output:
                install_memory_files(target, TOOLS["opencode"], dry_run=True)

            self.assertIn("would install canonical /memory command", output.getvalue())
            self.assertFalse((target / ".gitignore").exists())
            self.assertFalse((target / MEMORY_FILE).exists())

    def test_agent_prompt_requires_consent_based_memory_and_skill_use(self):
        prompt, _ = build_prompt(
            "agent",
            {"name": "planner", "description": "Plans work", "instructions": "Make a plan."},
        )
        self.assertIn("workflow-memory", prompt)
        self.assertIn("workflow-memory", prompt)
        self.assertIn("ask the user whether it should be saved", prompt)
        self.assertIn("Never save anything without explicit approval", prompt)

    def test_agent_prompt_only_uses_an_explicit_agent_model(self):
        item = {"name": "planner", "description": "Plans work", "instructions": "Make a plan."}
        prompt, _ = build_prompt("agent", item)
        self.assertNotIn("`model` frontmatter", prompt)

        prompt, _ = build_prompt(
            "agent",
            item,
            "opencode-go/claude-haiku-5-5",
        )
        self.assertIn(
            '`model` frontmatter field to exactly "opencode-go/claude-haiku-5-5"',
            prompt,
        )

    def test_generator_model_is_not_added_to_scaffolded_agent_prompts(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            plan = {
                "name": "sample",
                "generator": "opencode",
                "harnesses": ["opencode"],
                "model": "opencode-go/claude-haiku-5-5",
                "agents": [{"name": "planner", "description": "Plans work", "instructions": "Make a plan."}],
            }

            with redirect_stdout(StringIO()) as output:
                scaffold(plan, target, dry_run=True)

            self.assertNotIn("`model` frontmatter", output.getvalue())

    def test_bundled_skill_and_command_cover_all_memory_operations(self):
        skill = (
            Path(__file__).resolve().parents[2] / "src/awd_builder/resources/skills/workflow-memory/SKILL.md"
        ).read_text(encoding="utf-8")
        command = (Path(__file__).resolve().parents[2] / "src/awd_builder/resources/commands/memory.md").read_text(
            encoding="utf-8"
        )
        for operation in ("remember", "recall", "forget", "compact", "export", "import"):
            with self.subTest(operation=operation):
                self.assertIn(operation, skill)
                self.assertIn(operation, command)
        self.assertIn('"format": "awd-builder-workflow-memory"', skill)
        self.assertIn("Do not save unless the user explicitly agrees", skill)

    def test_reserved_memory_component_names_fail_before_creating_project_files(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            plan = {"tool": "claude-code", "commands": [{"name": "memory", "description": "custom"}]}
            with self.assertRaisesRegex(WorkflowError, "reserved"):
                scaffold(plan, target, dry_run=False)
            self.assertFalse((target / ".agents").exists())

    def test_rerun_keeps_existing_components_and_only_generates_missing_ones(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            tool = TOOLS["claude-code"]
            existing_paths = (
                target / CANONICAL_AGENTS / "existing-agent.md",
                target / CANONICAL_SKILLS / "existing-skill" / "SKILL.md",
                target / CANONICAL_COMMANDS / "existing-command.md",
            )
            for path in existing_paths:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("customized", encoding="utf-8")

            for external_skill in ("skill-creator", "command-creator"):
                (target / tool["skills_dir"] / external_skill).mkdir(parents=True)

            eval_file = target / CANONICAL_SKILLS / "eval-creator" / "SKILL.md"
            eval_file.parent.mkdir(parents=True)
            eval_file.write_text("customized eval skill", encoding="utf-8")

            plan = {
                "tool": "claude-code",
                "agents": [
                    {"name": "existing-agent", "description": "Existing"},
                    {"name": "new-agent", "description": "New"},
                ],
                "skills": [
                    {"name": "existing-skill", "description": "Existing"},
                    {"name": "new-skill", "description": "New"},
                ],
                "commands": [
                    {"name": "existing-command", "description": "Existing"},
                    {"name": "new-command", "description": "New"},
                ],
            }

            def generate_component(_tool_name, prompt, cwd, **_kwargs):
                rel_path = next(
                    line[len("Write exactly one file: ") :]
                    for line in prompt.splitlines()
                    if line.startswith("Write exactly one file: ")
                )
                destination = Path(cwd) / rel_path
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_text("generated\n", encoding="utf-8")
                return 0, "", ""

            with (
                patch("awd_builder.scaffold.workflow.run_agent", side_effect=generate_component) as run_agent,
                patch("awd_builder.sync.engine.find_executable") as find_executable,
                patch("awd_builder.sync.engine.run_checked") as run_checked,
                redirect_stdout(StringIO()),
            ):
                scaffold(plan, target, dry_run=False)
                scaffold(plan, target, dry_run=False)

            self.assertEqual(run_agent.call_count, 3)
            find_executable.assert_not_called()
            run_checked.assert_not_called()
            for path in existing_paths:
                self.assertEqual(path.read_text(encoding="utf-8"), "customized")
            self.assertEqual(eval_file.read_text(encoding="utf-8"), "customized eval skill")
            for kind, name in (("agents", "new-agent"), ("skills", "new-skill"), ("commands", "new-command")):
                rel_path = {
                    "agents": f".claude/agents/{name}.md",
                    "skills": f".claude/skills/{name}/SKILL.md",
                    "commands": f".claude/commands/{name}.md",
                }[kind]
                self.assertTrue((target / rel_path).read_text(encoding="utf-8").endswith("generated\n"))

    def test_scaffold_dispatches_to_codex_and_antigravity_generators(self):
        for generator in ("codex", "antigravity"):
            with self.subTest(generator=generator), tempfile.TemporaryDirectory() as temp:
                target = Path(temp)
                skills_dir = target / ".agents/skills"
                for helper in ("skill-creator", "command-creator"):
                    (skills_dir / helper).mkdir(parents=True)
                plan = {
                    "name": "sample",
                    "generator": generator,
                    "harnesses": [generator],
                    "agents": [{"name": "planner", "description": "Plans work."}],
                }

                def generate_component(tool_name, prompt, cwd, *, _generator=generator, **_kwargs):
                    rel_path = next(
                        line[len("Write exactly one file: ") :]
                        for line in prompt.splitlines()
                        if line.startswith("Write exactly one file: ")
                    )
                    destination = Path(cwd) / rel_path
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    destination.write_text(
                        "---\nname: planner\ndescription: Plans work.\n---\n\nPlan work.\n",
                        encoding="utf-8",
                    )
                    self.assertEqual(tool_name, _generator)
                    return 0, "", ""

                with (
                    patch("awd_builder.scaffold.workflow.run_agent", side_effect=generate_component) as agent,
                    patch("awd_builder.scaffold.workflow.sync_workflow") as sync,
                    redirect_stdout(StringIO()),
                ):
                    scaffold(plan, target, dry_run=False)

                agent.assert_called_once()
                sync.assert_called_once_with(
                    target,
                    [generator],
                    active_agents_harness=generator,
                    exclusions=("skill/eval-creator", "skill/skill-creator", "skill/command-creator"),
                )
                self.assertTrue((target / CANONICAL_AGENTS / "planner.md").is_file())
                self.assertTrue((target / CANONICAL_SKILLS / "eval-creator" / "SKILL.md").is_file())
                self.assertFalse((target / ".agents/skills/eval-creator").exists())

    def test_scaffold_fails_when_npx_missing_or_fails(self):
        from awd_builder.core.errors import WorkflowError

        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            plan = {
                "name": "sample",
                "generator": "claude-code",
                "harnesses": ["claude-code"],
                "external_skills": [{"repo": "anthropics/skills", "skill": "skill-creator"}],
            }
            with (
                patch("awd_builder.sync.engine.find_executable", side_effect=WorkflowError("npx not found")),
                redirect_stdout(StringIO()),
            ):
                with self.assertRaisesRegex(WorkflowError, "npx not found"):
                    scaffold(plan, target, dry_run=False)


if __name__ == "__main__":
    unittest.main()
