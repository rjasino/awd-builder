import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from awd_builder.core.constants import HARNESS_NAMES, WORKFLOW_HARNESS_NAMES  # noqa: E402
from awd_builder.core.errors import WorkflowError  # noqa: E402
from awd_builder.plan.exclusions import (  # noqa: E402
    workflow_eval_exclusions,
    workflow_external_skills,
    workflow_generator,
    workflow_harnesses,
    workflow_sync_exclusions,
)
from awd_builder.plan.validation import validate_plan  # noqa: E402


class HarnessPlanTests(unittest.TestCase):
    def test_multi_harness_plan_uses_separate_generator_and_targets(self):
        plan = {
            "name": "sample",
            "generator": "opencode",
            "harnesses": [
                "opencode",
                "claude-code",
                "codex",
                "github-copilot",
                "pi",
                "cursor",
                "antigravity",
            ],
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

    def test_codex_and_antigravity_are_supported_generators(self):
        for generator in ("codex", "antigravity"):
            with self.subTest(generator=generator):
                plan = {
                    "name": "sample",
                    "generator": generator,
                    "harnesses": ["codex", "antigravity"],
                    "model": "gemini-example" if generator == "antigravity" else "gpt-example",
                }
                validate_plan(plan)
                self.assertEqual(workflow_generator(plan), generator)

    def test_antigravity_agent_model_uses_supported_tiers(self):
        plan = {
            "name": "sample",
            "generator": "codex",
            "harnesses": ["antigravity"],
            "agents": [{"name": "planner", "description": "Plans work", "model": "gpt-model"}],
        }
        with self.assertRaisesRegex(WorkflowError, "inherit, flash, pro"):
            validate_plan(plan)
        plan["agents"][0]["model"] = "pro"
        validate_plan(plan)

    def test_app_harness_names_remain_separate_from_workflow_harnesses(self):
        self.assertNotIn("antigravity", HARNESS_NAMES)
        self.assertIn("antigravity", WORKFLOW_HARNESS_NAMES)

    def test_eval_exclusions_accept_canonical_route_ids(self):
        plan = {
            "name": "sample",
            "generator": "codex",
            "harnesses": ["codex"],
            "evals": {"exclude": ["skill/spec-kit", "skill/speckit-*", "skill/awd-*", "command/memory"]},
        }
        validate_plan(plan)
        self.assertEqual(
            workflow_eval_exclusions(plan),
            (
                "skill/eval-creator",
                "skill/skill-creator",
                "skill/command-creator",
                "skill/spec-kit",
                "skill/speckit-*",
                "skill/awd-*",
                "command/memory",
            ),
        )

    def test_eval_exclusions_reject_invalid_or_duplicate_routes(self):
        base = {"name": "sample", "generator": "codex", "harnesses": ["codex"]}
        for eval_settings in (
            {"exclude": "skill/spec-kit"},
            {"exclude": ["skills/spec-kit"]},
            {"exclude": ["skill/Spec-Kit"]},
            {"exclude": ["skill/Speckit-*"]},
            {"exclude": ["skill/-speckit"]},
            {"exclude": ["skill/spec-kit", "skill/spec-kit"]},
            {"include": ["skill/spec-kit"]},
        ):
            with self.subTest(eval_settings=eval_settings), self.assertRaises(WorkflowError):
                validate_plan({**base, "evals": eval_settings})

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

    def test_sync_exclusions_accept_canonical_route_ids(self):
        plan = {
            "name": "sample",
            "generator": "codex",
            "harnesses": ["codex"],
            "sync": {"exclude": ["skill/spec-kit", "skill/speckit-*", "agent/draft-?", "command/memory"]},
        }
        validate_plan(plan)
        self.assertEqual(
            workflow_sync_exclusions(plan),
            (
                "skill/eval-creator",
                "skill/skill-creator",
                "skill/command-creator",
                "skill/spec-kit",
                "skill/speckit-*",
                "agent/draft-?",
                "command/memory",
            ),
        )

    def test_sync_exclusions_reject_invalid_or_duplicate_routes(self):
        base = {"name": "sample", "generator": "codex", "harnesses": ["codex"]}
        for sync_settings in (
            "skill/spec-kit",
            {"exclude": "skill/spec-kit"},
            {"exclude": ["skills/spec-kit"]},
            {"exclude": ["skill/Spec-Kit"]},
            {"exclude": ["skill/-speckit"]},
            {"exclude": ["skill/spec-kit", "skill/spec-kit"]},
            {"include": ["skill/spec-kit"]},
        ):
            with self.subTest(sync_settings=sync_settings), self.assertRaises(WorkflowError):
                validate_plan({**base, "sync": sync_settings})

    def test_external_skills_defaults_and_custom_configuration(self):
        base = {"name": "sample", "generator": "codex", "harnesses": ["codex"]}
        self.assertEqual(
            workflow_external_skills(base),
            (("anthropics/skills", "skill-creator"), ("softaworks/agent-toolkit", "command-creator")),
        )
        empty_plan = {**base, "external_skills": []}
        validate_plan(empty_plan)
        self.assertEqual(workflow_external_skills(empty_plan), ())

        custom_plan = {
            **base,
            "external_skills": [{"repo": "example/repo", "skill": "custom-skill"}],
        }
        validate_plan(custom_plan)
        self.assertEqual(workflow_external_skills(custom_plan), (("example/repo", "custom-skill"),))

    def test_external_skills_rejects_invalid_entries(self):
        base = {"name": "sample", "generator": "codex", "harnesses": ["codex"]}
        for bad in (
            "skill-creator",
            ["skill-creator"],
            [{"repo": "anthropics/skills"}],
            [{"repo": "anthropics/skills", "skill": "Invalid_Name"}],
            [{"repo": "bad repo", "skill": "skill-creator"}],
            [{"repo": "a/b", "skill": "dup"}, {"repo": "c/d", "skill": "dup"}],
            [{"repo": "a/b", "skill": "ok", "extra": True}],
        ):
            with self.subTest(bad=bad), self.assertRaises(WorkflowError):
                validate_plan({**base, "external_skills": bad})


if __name__ == "__main__":
    unittest.main()
