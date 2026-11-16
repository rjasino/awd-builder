import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from awd_builder.lib import WorkflowError, validate_plan, workflow_generator, workflow_harnesses  # noqa: E402


class HarnessPlanTests(unittest.TestCase):
    def test_multi_harness_plan_uses_separate_generator_and_targets(self):
        plan = {
            "name": "sample",
            "generator": "opencode",
            "harnesses": ["opencode", "claude-code", "codex", "github-copilot", "pi", "cursor"],
            "agents": [],
            "skills": [],
            "commands": [],
        }
        validate_plan(plan)
        self.assertEqual(workflow_generator(plan), "opencode")
        self.assertEqual(workflow_harnesses(plan), plan["harnesses"])

    def test_legacy_single_tool_plan_remains_supported(self):
        plan = {"name": "legacy", "tool": "claude-code", "agents": [], "skills": [], "commands": []}
        validate_plan(plan)
        self.assertEqual(workflow_generator(plan), "claude-code")
        self.assertEqual(workflow_harnesses(plan), ["claude-code"])

    def test_unknown_or_duplicate_harnesses_are_rejected(self):
        for harnesses in (["unknown"], ["codex", "codex"]):
            with self.subTest(harnesses=harnesses), self.assertRaises(WorkflowError):
                validate_plan({"name": "invalid", "generator": "claude-code", "harnesses": harnesses})

    def test_codex_is_a_sync_harness_not_a_generator(self):
        with self.assertRaisesRegex(WorkflowError, "'generator' must be one of"):
            validate_plan({
                "name": "sample",
                "generator": "codex",
                "harnesses": ["codex"],
            })

    def test_opencode_generator_model_uses_provider_model_format(self):
        plan = {
            "name": "sample",
            "generator": "opencode",
            "harnesses": ["claude-code"],
            "model": "sonnet",
        }
        with self.assertRaisesRegex(WorkflowError, "provider/model"):
            validate_plan(plan)
        plan["model"] = "opencode-go/claude-haiku-5-5"
        validate_plan(plan)

    def test_opencode_target_agent_model_uses_provider_model_format(self):
        plan = {
            "name": "sample",
            "generator": "claude-code",
            "harnesses": ["opencode"],
            "agents": [
                {"name": "planner", "description": "Plans work", "model": "sonnet"}
            ],
        }
        with self.assertRaisesRegex(WorkflowError, "provider/model"):
            validate_plan(plan)
        plan["agents"][0]["model"] = "opencode-go/claude-haiku-5-5#high"
        validate_plan(plan)


if __name__ == "__main__":
    unittest.main()
