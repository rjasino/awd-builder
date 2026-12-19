import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from awd_builder.cli.commands.enhance import run as enhance_run  # noqa: E402
from awd_builder.core.errors import WorkflowError  # noqa: E402
from awd_builder.sync.enhance import canonical_target, enhance_canonical_files, enhance_component  # noqa: E402


class EnhanceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.target = Path(self.temp.name)
        (self.target / ".awd-builder/canonical/agents").mkdir(parents=True)
        (self.target / ".awd-builder/canonical/agents/planner.md").write_text(
            "---\nname: planner\ndescription: Plans work\n---\n\nPlan carefully.\n",
            encoding="utf-8",
        )
        (self.target / "workflow-plan.yaml").write_text(
            "name: sample\n"
            "generator: opencode\n"
            "model: opencode/test-model\n"
            "harnesses: [opencode, claude-code]\n",
            encoding="utf-8",
        )
        (self.target / "enhancement.md").write_text("Add concrete acceptance criteria.\n", encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def make_args(self, **overrides):
        values = {
            "path": str(self.target),
            "file": ".awd-builder/canonical/agents/planner.md",
            "instructions": "enhancement.md",
            "workflow_plan": "workflow-plan.yaml",
            "dry_run": False,
        }
        values.update(overrides)
        return type("Args", (), values)()

    @patch("awd_builder.sync.enhance.sync_workflow")
    @patch("awd_builder.sync.enhance.run_agent")
    def test_uses_configured_generator_and_model_then_syncs_harnesses(self, run_agent, sync_workflow):
        run_agent.return_value = (0, "", "")
        with redirect_stdout(StringIO()):
            self.assertEqual(enhance_run(self.make_args()), 0)

        call = run_agent.call_args
        self.assertEqual(call[0][0], "opencode")
        self.assertIn("Add concrete acceptance criteria.", call[0][1])
        self.assertIn(".awd-builder/canonical/agents/planner.md", call[0][1])
        self.assertEqual(call[1]["model"], "opencode/test-model")
        self.assertTrue(call[1]["write"])
        sync_workflow.assert_called_once_with(
            self.target.resolve(),
            ["opencode", "claude-code"],
            active_agents_harness="opencode",
            exclusions=("skill/eval-creator", "skill/skill-creator", "skill/command-creator"),
        )

    @patch("awd_builder.sync.enhance.sync_workflow")
    @patch("awd_builder.sync.enhance.run_agent")
    def test_dry_run_does_not_call_generator_or_sync(self, run_agent, sync_workflow):
        with redirect_stdout(StringIO()):
            self.assertEqual(enhance_run(self.make_args(dry_run=True)), 0)
        run_agent.assert_not_called()
        sync_workflow.assert_not_called()

    @patch("awd_builder.sync.enhance.run_agent")
    def test_component_dry_run_does_not_migrate_legacy_files(self, run_agent):
        canonical_root = self.target / ".awd-builder/canonical"
        import shutil

        shutil.rmtree(canonical_root)
        legacy_file = self.target / ".agents/agents/planner.md"
        legacy_file.parent.mkdir(parents=True)
        legacy_file.write_text("legacy planner\n", encoding="utf-8")

        with redirect_stdout(StringIO()):
            enhance_component(
                self.target,
                file_arg=".agents/agents/planner.md",
                instructions_arg="enhancement.md",
                workflow_plan_arg="workflow-plan.yaml",
                dry_run=True,
            )

        run_agent.assert_not_called()
        self.assertFalse(canonical_root.exists())
        self.assertEqual(legacy_file.read_text(encoding="utf-8"), "legacy planner\n")

    @patch("awd_builder.sync.enhance.sync_workflow")
    @patch("awd_builder.sync.enhance.run_agent")
    def test_generator_failure_does_not_sync(self, run_agent, sync_workflow):
        run_agent.return_value = (1, "", "generation failed")
        with redirect_stderr(StringIO()), redirect_stdout(StringIO()):
            self.assertEqual(enhance_run(self.make_args()), 2)
        sync_workflow.assert_not_called()

    @patch("awd_builder.sync.enhance.sync_workflow")
    @patch("awd_builder.sync.enhance.run_agent")
    def test_batch_failure_restores_all_selected_canonical_files(self, run_agent, sync_workflow):
        first = self.target / ".awd-builder/canonical/agents/planner.md"
        second = self.target / ".awd-builder/canonical/agents/reviewer.md"
        second.write_text("Original reviewer.\n", encoding="utf-8")
        original_first = first.read_bytes()
        original_second = second.read_bytes()

        def fake_agent(generator, prompt, target, write=False, **kwargs):
            canonical_relative = prompt.split("Edit exactly this existing file: ", 1)[1].splitlines()[0]
            canonical_file = Path(target) / canonical_relative
            canonical_file.write_text("partial generated content\n", encoding="utf-8")
            if canonical_file == second:
                return (1, "", "generation failed")
            return (0, "", "")

        run_agent.side_effect = fake_agent
        workflow_plan = {
            "generator": "opencode",
            "harnesses": ["opencode"],
            "agents": [],
        }

        with redirect_stdout(StringIO()), self.assertRaisesRegex(WorkflowError, "enhancement failed"):
            enhance_canonical_files(
                self.target,
                file_args=[
                    ".awd-builder/canonical/agents/planner.md",
                    ".awd-builder/canonical/agents/reviewer.md",
                ],
                instructions_label="inline --request",
                instructions="Improve both agents.",
                workflow_plan=workflow_plan,
            )

        self.assertEqual(first.read_bytes(), original_first)
        self.assertEqual(second.read_bytes(), original_second)
        sync_workflow.assert_not_called()

    def test_rejects_target_outside_canonical_folders(self):
        (self.target / "other.md").write_text("not canonical\n", encoding="utf-8")
        with self.assertRaisesRegex(WorkflowError, "canonical workflow folders"):
            canonical_target(self.target, "other.md")

    def test_accepts_scripts_and_gates_canonical_targets(self):
        (self.target / ".awd-builder/canonical/scripts/check").mkdir(parents=True)
        script_file = self.target / ".awd-builder/canonical/scripts/check/run.py"
        script_file.write_text("print('ok')\n", encoding="utf-8")
        (self.target / ".awd-builder/canonical/gates").mkdir(parents=True)
        gate_file = self.target / ".awd-builder/canonical/gates/pre-check.yaml"
        gate_file.write_text("name: pre-check\n", encoding="utf-8")

        _, script_rel = canonical_target(self.target, ".awd-builder/canonical/scripts/check/run.py")
        _, gate_rel = canonical_target(self.target, ".awd-builder/canonical/gates/pre-check.yaml")
        self.assertEqual(script_rel, ".awd-builder/canonical/scripts/check/run.py")
        self.assertEqual(gate_rel, ".awd-builder/canonical/gates/pre-check.yaml")

    def test_rejects_missing_instructions_file(self):
        with redirect_stderr(StringIO()):
            self.assertEqual(enhance_run(self.make_args(instructions="missing.md")), 2)


if __name__ == "__main__":
    unittest.main()
