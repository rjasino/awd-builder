"""Tests for the configurable script runtime (default shell, plan-level and per-script choice)."""

import tempfile
import unittest
from pathlib import Path

import yaml

from awd_builder.core.constants import DEFAULT_SCRIPT_RUNTIME, resolve_script_runtime
from awd_builder.core.errors import WorkflowError
from awd_builder.plan.validation import validate_plan
from awd_builder.scaffold.scripts import scaffold_scripts_and_gates, script_spec_data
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


if __name__ == "__main__":
    unittest.main()
