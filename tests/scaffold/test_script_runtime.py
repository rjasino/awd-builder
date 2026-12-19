"""Tests for the configurable script runtime (default shell, plan-level and per-script choice)."""

import tempfile
import unittest
from pathlib import Path

import yaml

from awd_builder.cli.main import main as cli_main
from awd_builder.core.constants import DEFAULT_SCRIPT_RUNTIME, resolve_script_runtime
from awd_builder.core.errors import WorkflowError
from awd_builder.plan.validation import validate_plan
from awd_builder.scaffold.manifest import load_canonical_manifest
from awd_builder.scaffold.scripts import (
    retrofit_script_runtime,
    scaffold_scripts_and_gates,
    script_spec_data,
)
from awd_builder.sync.engine import sync_workflow
from awd_builder.sync.gates import append_gate_instructions

_GATE = [
    {"name": "g", "kind": "script", "script": "check", "when": "before", "on_fail": "block"}
]


def _plan(**extra):
    plan = {
        "name": "wf",
        "generator": "claude-code",
        "harnesses": ["claude-code"],
        "agents": [{"name": "worker", "description": "Does work."}],
        "scripts": [{"name": "check", "description": "Check a value."}],
    }
    plan.update(extra)
    return plan


def _scaffold(plan):
    tmp = tempfile.TemporaryDirectory()
    target = Path(tmp.name)
    scaffold_scripts_and_gates(plan, target, dry_run=False)
    return tmp, target / ".awd-builder/canonical/scripts/check"


class DefaultRuntimeTests(unittest.TestCase):
    def test_default_is_shell(self):
        self.assertEqual(DEFAULT_SCRIPT_RUNTIME, "shell")
        self.assertEqual(resolve_script_runtime({"name": "x"}), "shell")

    def test_omitted_runtime_scaffolds_shell(self):
        tmp, script_dir = _scaffold(_plan())
        with tmp:
            spec = yaml.safe_load((script_dir / "spec.yaml").read_text(encoding="utf-8"))
            self.assertEqual(spec["runtime"], "shell")
            self.assertEqual(spec["entrypoint"], "run.sh")
            self.assertTrue((script_dir / "run.sh").is_file())
            self.assertFalse((script_dir / "run.py").exists())

    def test_sync_uses_sh_when_spec_omits_runtime(self):
        out = append_gate_instructions("Body.\n", _GATE, {"check": {"name": "check"}})
        self.assertIn("`sh .awd-builder/canonical/scripts/check/run.sh`", out)

    def test_explicit_python_preserved(self):
        plan = _plan(scripts=[{"name": "check", "description": "d", "runtime": "python"}])
        tmp, script_dir = _scaffold(plan)
        with tmp:
            self.assertTrue((script_dir / "run.py").is_file())
        out = append_gate_instructions("B\n", _GATE, {"check": {"runtime": "python"}})
        self.assertIn("python .awd-builder/canonical/scripts/check/run.py", out)


class PlanLevelRuntimeTests(unittest.TestCase):
    def test_plan_level_runtime_inherited(self):
        tmp, script_dir = _scaffold(_plan(script_runtime="node"))
        with tmp:
            self.assertTrue((script_dir / "run.js").is_file())
            spec = yaml.safe_load((script_dir / "spec.yaml").read_text(encoding="utf-8"))
            self.assertEqual(spec["runtime"], "node")

    def test_per_script_overrides_plan_level(self):
        plan = _plan(
            script_runtime="node",
            scripts=[{"name": "check", "description": "d", "runtime": "python"}],
        )
        tmp, script_dir = _scaffold(plan)
        with tmp:
            self.assertTrue((script_dir / "run.py").is_file())

    def test_valid_values_accepted(self):
        for value in ("python", "node", "shell"):
            validate_plan(_plan(script_runtime=value))

    def test_spec_data_defaults_to_shell(self):
        self.assertEqual(script_spec_data({"name": "a", "description": "d"})["entrypoint"], "run.sh")


class InvalidRuntimeTests(unittest.TestCase):
    def test_invalid_plan_level_values_rejected(self):
        for bad in ("ruby", "", "Shell", None, 123):
            with self.subTest(value=bad), self.assertRaises(WorkflowError) as ctx:
                validate_plan(_plan(script_runtime=bad))
            self.assertIn("python, shell, node", str(ctx.exception))

    def test_invalid_per_script_values_rejected(self):
        for bad in ("ruby", "", "Shell", None, 123):
            plan = _plan(scripts=[{"name": "check", "description": "d", "runtime": bad}])
            with self.subTest(value=bad), self.assertRaises(WorkflowError):
                validate_plan(plan)


class RetrofitRuntimeTests(unittest.TestCase):
    def _setup_scaffolded_project(self, tmp_path: Path, plan: dict) -> dict[str, Path]:
        (tmp_path / "workflow-plan.yaml").write_text(
            yaml.safe_dump(plan, sort_keys=False), encoding="utf-8"
        )
        scaffold_scripts_and_gates(plan, tmp_path, dry_run=False)
        agent_path = tmp_path / ".awd-builder/canonical/agents/worker.md"
        skill_path = tmp_path / ".awd-builder/canonical/skills/helper/SKILL.md"
        cmd_path = tmp_path / ".awd-builder/canonical/commands/run.md"
        agent_path.parent.mkdir(parents=True, exist_ok=True)
        skill_path.parent.mkdir(parents=True, exist_ok=True)
        cmd_path.parent.mkdir(parents=True, exist_ok=True)
        agent_path.write_text("---\nname: worker\ndescription: Does work.\n---\n\nWorker body.\n", encoding="utf-8")
        skill_path.write_text("---\nname: helper\ndescription: Helps.\n---\n\nSkill body.\n", encoding="utf-8")
        cmd_path.write_text("---\ndescription: Runs.\n---\n\nCommand body.\n", encoding="utf-8")
        sync_workflow(tmp_path, ["claude-code"])
        return {"agent": agent_path, "skill": skill_path, "command": cmd_path}

    def test_retrofit_starter_preserves_agents_skills_commands(self):
        plan = _plan(
            skills=[{"name": "helper", "description": "Helps."}],
            commands=[{"name": "run", "description": "Runs."}],
            gates=_GATE + [{"name": "g2", "kind": "script", "script": "check", "applies_to": ["agent/worker"], "when": "before", "on_fail": "block"}],
        )
        plan["gates"] = [{"name": "g", "kind": "script", "script": "check", "applies_to": ["agent/worker"], "when": "before", "on_fail": "block"}]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            components = self._setup_scaffolded_project(root, plan)
            before_bytes = {k: p.read_bytes() for k, p in components.items()}

            summary = retrofit_script_runtime(
                plan, root, "python", plan_path=root / "workflow-plan.yaml"
            )
            sync_workflow(root, ["claude-code"])

            self.assertEqual(summary["migrated"], ["check"])
            self.assertEqual(summary["kept_custom"], [])
            script_dir = root / ".awd-builder/canonical/scripts/check"
            self.assertTrue((script_dir / "run.py").is_file())
            self.assertFalse((script_dir / "run.sh").exists())
            spec = yaml.safe_load((script_dir / "spec.yaml").read_text(encoding="utf-8"))
            self.assertEqual(spec["runtime"], "python")
            self.assertEqual(spec["entrypoint"], "run.py")

            saved_plan = yaml.safe_load((root / "workflow-plan.yaml").read_text(encoding="utf-8"))
            self.assertEqual(saved_plan["script_runtime"], "python")

            manifest = load_canonical_manifest(root)
            self.assertIn(".awd-builder/canonical/scripts/check/run.py", manifest["files"])
            self.assertNotIn(".awd-builder/canonical/scripts/check/run.sh", manifest["files"])

            for k, p in components.items():
                self.assertEqual(p.read_bytes(), before_bytes[k])

            synced_agent = (root / ".claude/agents/worker.md").read_text(encoding="utf-8")
            self.assertIn("python .awd-builder/canonical/scripts/check/run.py", synced_agent)
            self.assertNotIn("run.sh", synced_agent)

    def test_retrofit_warns_and_keeps_custom_script_but_migrates_starter(self):
        plan = _plan(
            scripts=[
                {"name": "check", "description": "Check a value."},
                {"name": "custom", "description": "Custom logic."},
            ]
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._setup_scaffolded_project(root, plan)
            custom_sh = root / ".awd-builder/canonical/scripts/custom/run.sh"
            custom_body = "#!/usr/bin/env sh\necho '{\"ok\": true, \"custom\": 1}'\n"
            custom_sh.write_text(custom_body, encoding="utf-8")

            messages = []
            summary = retrofit_script_runtime(
                plan, root, "node", plan_path=root / "workflow-plan.yaml", output_fn=messages.append
            )

            self.assertEqual(summary["migrated"], ["check"])
            self.assertEqual(summary["kept_custom"], ["custom"])
            self.assertTrue((root / ".awd-builder/canonical/scripts/check/run.js").is_file())
            self.assertFalse((root / ".awd-builder/canonical/scripts/check/run.sh").exists())
            self.assertEqual(custom_sh.read_text(encoding="utf-8"), custom_body)
            custom_spec = yaml.safe_load(
                (root / ".awd-builder/canonical/scripts/custom/spec.yaml").read_text(encoding="utf-8")
            )
            self.assertEqual(custom_spec["runtime"], "shell")
            self.assertTrue(any("custom" in m and "warning" in m for m in messages))

    def test_retrofit_warns_on_stale_component_prose_without_modifying_file(self):
        plan = _plan()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            components = self._setup_scaffolded_project(root, plan)
            components["agent"].write_text(
                "---\nname: worker\ndescription: Does work.\n---\n\nRun `.awd-builder/canonical/scripts/check/run.sh`.\n",
                encoding="utf-8",
            )
            original = components["agent"].read_text(encoding="utf-8")
            messages = []
            retrofit_script_runtime(plan, root, "python", output_fn=messages.append)
            self.assertEqual(components["agent"].read_text(encoding="utf-8"), original)
            self.assertTrue(any("still mentions 'run.sh'" in m for m in messages))

    def test_cli_scaffold_runtime_dry_run_and_apply(self):
        plan = _plan(
            gates=[{"name": "g", "kind": "script", "script": "check", "applies_to": ["agent/worker"], "when": "before", "on_fail": "block"}]
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._setup_scaffolded_project(root, plan)

            rc_dry = cli_main(["scaffold", "runtime", str(root), "--runtime", "node", "--dry-run"])
            self.assertEqual(rc_dry, 0)
            self.assertTrue((root / ".awd-builder/canonical/scripts/check/run.sh").is_file())
            self.assertFalse((root / ".awd-builder/canonical/scripts/check/run.js").exists())

            rc = cli_main(["scaffold", "runtime", str(root), "--runtime", "node"])
            self.assertEqual(rc, 0)
            self.assertTrue((root / ".awd-builder/canonical/scripts/check/run.js").is_file())
            synced_agent = (root / ".claude/agents/worker.md").read_text(encoding="utf-8")
            self.assertIn("node .awd-builder/canonical/scripts/check/run.js", synced_agent)


if __name__ == "__main__":
    unittest.main()
