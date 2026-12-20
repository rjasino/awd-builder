"""Tests for normalized Plan model, content-based kind detection, and generator_model."""

from __future__ import annotations

import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from awd_builder.cli.main import main
from awd_builder.core.errors import WorkflowError
from awd_builder.plan.loader import load_normalized_plan, load_plan
from awd_builder.plan.model import Plan, detect_plan_kind, normalize_plan, resolve_generator_model


class PlanModelTests(unittest.TestCase):
    def test_detect_plan_kind_by_content_ignoring_filename(self) -> None:
        wf = {"name": "flow", "generator": "opencode", "harnesses": ["opencode"]}
        app = {"name": "myapp", "integration": "opencode"}
        self.assertEqual(detect_plan_kind(wf, Path("custom.yaml")), "workflow")
        self.assertEqual(detect_plan_kind(wf, Path("app-workflow-plan.yaml")), "workflow")
        self.assertEqual(detect_plan_kind(app, Path("custom.yaml")), "app")
        self.assertEqual(detect_plan_kind({}, Path("app-workflow-plan.yaml")), "app")
        self.assertEqual(detect_plan_kind({}, Path("anything.yaml")), "workflow")

    def test_normalize_workflow_plan_resolves_aliases_and_legacy_tool(self) -> None:
        raw = {
            "name": "legacy-flow",
            "tool": "claude-code",
            "harnesses": ["agy", "claude-code"],
            "model": "sonnet",
            "sync": {"exclude": ["skill/custom"]},
        }
        plan = normalize_plan(raw, Path("custom-name.yaml"))
        self.assertIsInstance(plan, Plan)
        self.assertEqual(plan.kind, "workflow")
        self.assertEqual(plan.generator, "claude-code")
        self.assertEqual(plan.generator_model, "sonnet")
        self.assertEqual(plan.harnesses, ("antigravity", "claude-code"))
        self.assertIn("skill/custom", plan.exclusions)
        self.assertEqual(plan.raw, raw)

    def test_normalize_app_plan_maps_legacy_integration(self) -> None:
        raw = {"name": "my-app", "integration": "claude"}
        plan = normalize_plan(raw, Path("renamed-app.yaml"))
        self.assertEqual(plan.kind, "app")
        self.assertEqual(plan.harnesses, ("claude-code",))
        self.assertIsNone(plan.generator)
        self.assertIsNone(plan.generator_model)

    def test_resolve_generator_model_rules(self) -> None:
        self.assertIsNone(resolve_generator_model({"name": "x"}))
        self.assertEqual(resolve_generator_model({"model": "sonnet"}), "sonnet")
        self.assertEqual(resolve_generator_model({"generator_model": "sonnet"}), "sonnet")
        self.assertEqual(
            resolve_generator_model({"model": "sonnet", "generator_model": "sonnet"}),
            "sonnet",
        )
        with self.assertRaisesRegex(WorkflowError, "model.*generator_model"):
            resolve_generator_model({"model": "sonnet", "generator_model": "opus"})

    def test_load_plan_accepts_generator_model_and_rejects_conflict(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            good = project / "good.yaml"
            good.write_text(
                "name: flow\ngenerator: claude-code\ngenerator_model: sonnet\nharnesses: [claude-code]\n",
                encoding="utf-8",
            )
            loaded = load_plan(good)
            self.assertEqual(resolve_generator_model(loaded), "sonnet")

            conflict = project / "conflict.yaml"
            conflict.write_text(
                "name: flow\ngenerator: claude-code\nmodel: sonnet\ngenerator_model: opus\nharnesses: [claude-code]\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(WorkflowError, "model.*generator_model"):
                load_plan(conflict)

    def test_sync_and_switch_work_with_renamed_app_and_workflow_plans(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            agents = project / ".awd-builder/canonical/agents"
            agents.mkdir(parents=True)
            (agents / "planner.md").write_text("---\ndescription: Plans\n---\n\nPlan.\n", encoding="utf-8")

            app_file = project / "custom-app.yaml"
            app_file.write_text("name: sample-app\nintegration: opencode\n", encoding="utf-8")
            self.assertEqual(load_normalized_plan(app_file).kind, "app")

            out = io.StringIO()
            with redirect_stdout(out):
                code = main(["sync", str(project), "--plan", "custom-app.yaml", "--dry-run"])
            self.assertEqual(code, 0)
            self.assertIn("opencode", out.getvalue())

            out = io.StringIO()
            with redirect_stdout(out):
                code = main(["switch", "opencode", str(project), "--plan", "custom-app.yaml", "--dry-run"])
            self.assertEqual(code, 0)
            self.assertIn("Would switch active harness to opencode", out.getvalue())


if __name__ == "__main__":
    unittest.main()
