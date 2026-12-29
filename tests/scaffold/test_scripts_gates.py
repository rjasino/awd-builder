"""Tests for deterministic scripts and gates (validation, scaffolding, execution, and sync)."""

import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from awd_builder.core.errors import WorkflowError
from awd_builder.plan.validation import validate_plan
from awd_builder.scaffold.prompts import build_prompt
from awd_builder.scaffold.scripts import (
    run_script_with_schema,
    scaffold_scripts_and_gates,
    unreferenced_script_warnings,
)
from awd_builder.scaffold.workflow import scaffold
from awd_builder.sync.gates import append_gate_instructions
from awd_builder.sync.outputs import build_outputs


def _base_plan(**extra):
    plan = {
        "name": "order-workflow",
        "generator": "claude-code",
        "harnesses": ["claude-code", "codex"],
        "agents": [
            {
                "name": "fulfillment",
                "description": "Processes paid customer orders.",
            }
        ],
        "commands": [
            {
                "name": "ship",
                "description": "Ship an order.",
            }
        ],
    }
    plan.update(extra)
    return plan


class ScriptsAndGatesTests(unittest.TestCase):
    def test_validate_plan_accepts_scripts_and_gates(self):
        plan = _base_plan(
            scripts=[
                {
                    "name": "check-payment",
                    "description": "Verify payment status.",
                    "runtime": "python",
                    "input_schema": {"type": "object", "required": ["order_id"]},
                    "output_schema": {"type": "object", "required": ["paid"]},
                }
            ],
            gates=[
                {
                    "name": "require-paid-order",
                    "kind": "script",
                    "script": "check-payment",
                    "applies_to": ["agent/fulfillment", "command/ship"],
                    "when": "before",
                    "on_fail": "block",
                },
                {
                    "name": "refund-approval",
                    "kind": "approval",
                    "applies_to": ["agent/fulfillment"],
                    "when": "before",
                    "on_fail": "escalate",
                    "message": "Confirm refund with finance lead.",
                },
            ],
        )
        validate_plan(plan)

    def test_validate_plan_rejects_unknown_script_reference(self):
        plan = _base_plan(
            scripts=[{"name": "check-payment", "description": "Verify payment."}],
            gates=[
                {
                    "name": "bad-gate",
                    "kind": "script",
                    "script": "missing-script",
                    "applies_to": ["agent/fulfillment"],
                }
            ],
        )
        with self.assertRaises(WorkflowError):
            validate_plan(plan)

    def test_validate_plan_rejects_gate_script_when_scripts_are_omitted(self):
        plan = _base_plan(
            gates=[
                {
                    "name": "bad-gate",
                    "kind": "script",
                    "script": "missing-script",
                    "applies_to": ["agent/fulfillment"],
                }
            ]
        )
        with self.assertRaisesRegex(WorkflowError, "unknown script"):
            validate_plan(plan)

    def test_validate_plan_rejects_invalid_applies_to_route(self):
        plan = _base_plan(
            gates=[
                {
                    "name": "bad-route-gate",
                    "kind": "approval",
                    "applies_to": ["invalid_route"],
                }
            ]
        )
        with self.assertRaises(WorkflowError):
            validate_plan(plan)

    def test_scaffold_and_run_script_with_schema(self):
        plan = _base_plan(
            scripts=[
                {
                    "name": "check-payment",
                    "description": "Verify payment status.",
                    "runtime": "python",
                    "input_schema": {"type": "object", "required": ["order_id"]},
                    "output_schema": {"type": "object", "required": ["paid"]},
                }
            ],
            gates=[
                {
                    "name": "require-paid-order",
                    "kind": "script",
                    "script": "check-payment",
                    "applies_to": ["agent/fulfillment"],
                }
            ],
        )
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            scaffold_scripts_and_gates(plan, target, dry_run=False)
            script_dir = target / ".awd-builder/canonical/scripts/check-payment"
            self.assertTrue((script_dir / "spec.yaml").is_file())
            self.assertTrue((script_dir / "run.py").is_file())
            self.assertTrue((target / ".awd-builder/canonical/gates/require-paid-order.yaml").is_file())

            ok, data, err = run_script_with_schema(script_dir, {"order_id": "ORD-123"})
            self.assertTrue(ok, err)
            self.assertIn("paid", data)

            ok_bad, _, err_bad = run_script_with_schema(script_dir, {})
            self.assertFalse(ok_bad)
            self.assertIn("order_id", err_bad)

    def test_run_script_rejects_entrypoint_outside_script_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            script_dir = target / "script"
            script_dir.mkdir()
            (script_dir / "spec.yaml").write_text(
                "runtime: python\nentrypoint: ../outside.py\n",
                encoding="utf-8",
            )
            (target / "outside.py").write_text("print('executed')\n", encoding="utf-8")

            ok, data, error = run_script_with_schema(script_dir, {})

            self.assertFalse(ok)
            self.assertIsNone(data)
            self.assertIn("inside its script directory", error)

    def test_run_script_timeout_returns_controlled_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            script_dir = target / "script"
            script_dir.mkdir()
            (script_dir / "spec.yaml").write_text(
                "runtime: python\nentrypoint: run.py\n",
                encoding="utf-8",
            )
            (script_dir / "run.py").write_text("pass\n", encoding="utf-8")

            with patch(
                "awd_builder.scaffold.scripts.subprocess.run",
                side_effect=subprocess.TimeoutExpired("python", 1),
            ):
                ok, data, error = run_script_with_schema(script_dir, {}, timeout=1)

            self.assertFalse(ok)
            self.assertIsNone(data)
            self.assertEqual(error, "script timed out after 1 seconds")

    def test_sync_injects_gate_instructions_and_fallback_warnings(self):
        plan = _base_plan(
            scripts=[{"name": "check-payment", "description": "Verify payment status."}],
            gates=[
                {
                    "name": "require-paid-order",
                    "kind": "script",
                    "script": "check-payment",
                    "applies_to": ["agent/fulfillment", "command/ship"],
                    "when": "before",
                    "on_fail": "block",
                }
            ],
        )
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            scaffold_scripts_and_gates(plan, target, dry_run=False)
            agents_dir = target / ".awd-builder/canonical/agents"
            commands_dir = target / ".awd-builder/canonical/commands"
            agents_dir.mkdir(parents=True, exist_ok=True)
            commands_dir.mkdir(parents=True, exist_ok=True)
            (agents_dir / "fulfillment.md").write_text(
                "---\nname: fulfillment\ndescription: Processes paid orders.\n---\nFulfill the order.\n",
                encoding="utf-8",
            )
            (commands_dir / "ship.md").write_text(
                "---\ndescription: Ship an order.\n---\nShip $ARGUMENTS.\n",
                encoding="utf-8",
            )

            outputs, warnings = build_outputs(target, ["claude-code", "codex"], active_agents_harness="codex")
            claude_agent = outputs[Path(".claude/agents/fulfillment.md")].decode("utf-8")
            codex_cmd = outputs[Path(".agents/skills/awd-command-ship/SKILL.md")].decode("utf-8")

            self.assertIn("## Mandatory Gates", claude_agent)
            self.assertIn("require-paid-order", claude_agent)
            self.assertIn("sh .awd-builder/canonical/scripts/check-payment/run.sh", claude_agent)
            self.assertIn("## Mandatory Gates", codex_cmd)
            self.assertTrue(
                any(
                    "codex: gate 'require-paid-order' on agent/fulfillment relies on prompt-level enforcement" in w
                    for w in warnings
                )
            )

    def test_sync_injects_gate_instructions_into_skills(self):
        plan = _base_plan(
            scripts=[{"name": "check-payment", "description": "Verify payment status."}],
            gates=[
                {
                    "name": "require-paid-order",
                    "kind": "script",
                    "script": "check-payment",
                    "applies_to": ["skill/order-check"],
                    "when": "before",
                    "on_fail": "block",
                }
            ],
        )
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            scaffold_scripts_and_gates(plan, target, dry_run=False)
            skill_dir = target / ".awd-builder/canonical/skills/order-check"
            skill_dir.mkdir(parents=True, exist_ok=True)
            (skill_dir / "SKILL.md").write_text(
                "---\nname: order-check\ndescription: Check order readiness.\n---\nCheck the order.\n",
                encoding="utf-8",
            )

            outputs, warnings = build_outputs(target, ["claude-code", "codex"], active_agents_harness="codex")
            claude_skill = outputs[Path(".claude/skills/order-check/SKILL.md")].decode("utf-8")
            codex_skill = outputs[Path(".agents/skills/order-check/SKILL.md")].decode("utf-8")

            self.assertIn("## Mandatory Gates", claude_skill)
            self.assertIn("sh .awd-builder/canonical/scripts/check-payment/run.sh", claude_skill)
            self.assertIn("## Mandatory Gates", codex_skill)
            self.assertTrue(
                any(
                    "codex: gate 'require-paid-order' on skill/order-check relies on prompt-level enforcement" in w
                    for w in warnings
                )
            )

    def test_append_gate_instructions_is_idempotent(self):
        gates = [
            {
                "name": "require-paid-order",
                "kind": "script",
                "script": "check-payment",
                "when": "before",
                "on_fail": "block",
            }
        ]
        scripts = {"check-payment": {"runtime": "python", "entrypoint": "run.py"}}
        once = append_gate_instructions("Body.\n", gates, scripts)
        twice = append_gate_instructions(once, gates, scripts)
        self.assertEqual(once, twice)
        self.assertEqual(twice.count("## Mandatory Gates"), 1)

    def test_append_gate_instructions_merges_existing_section(self):
        gates = [
            {
                "name": "require-onboarding",
                "kind": "onboarding",
                "when": "before",
                "on_fail": "block",
            }
        ]
        body = (
            "Body.\n\n## Mandatory Gates\n\n"
            "- **require-manual-approval** (BEFORE): Confirm with a reviewer.\n\n"
            "## Follow-up\nKeep this section.\n"
        )

        rendered = append_gate_instructions(body, gates, {})

        self.assertIn("- **require-manual-approval** (BEFORE): Confirm with a reviewer.", rendered)
        self.assertIn("- **require-onboarding** (BEFORE): Verify", rendered)
        self.assertIn("## Follow-up\nKeep this section.", rendered)
        self.assertEqual(rendered.count("## Mandatory Gates"), 1)
        self.assertEqual(append_gate_instructions(rendered, gates, {}), rendered)

    def test_build_prompt_includes_matching_gates_and_scripts(self):
        item = {
            "name": "order-check",
            "description": "Check order readiness.",
            "instructions": "Run validation before proceeding.",
        }
        scripts = [
            {
                "name": "check-payment",
                "description": "Verify payment status.",
                "runtime": "python",
                "input_schema": {"type": "object", "required": ["order_id"]},
                "output_schema": {"type": "object", "required": ["paid"]},
            }
        ]
        gates = [
            {
                "name": "require-paid-order",
                "kind": "script",
                "script": "check-payment",
                "applies_to": ["skill/order-check"],
                "when": "before",
                "on_fail": "block",
            }
        ]
        prompt, rel_path = build_prompt("skill", item, scripts=scripts, gates=gates)
        self.assertEqual(rel_path, ".awd-builder/canonical/skills/order-check/SKILL.md")
        self.assertIn("require-paid-order", prompt)
        self.assertIn(".awd-builder/canonical/scripts/check-payment/run.py", prompt)
        self.assertIn("order_id", prompt)

    def test_unreferenced_script_warnings(self):
        plan = _base_plan(
            scripts=[
                {"name": "check-payment", "description": "Referenced by gate."},
                {"name": "orphan-script", "description": "Not referenced anywhere."},
            ],
            gates=[
                {
                    "name": "require-paid-order",
                    "kind": "script",
                    "script": "check-payment",
                    "applies_to": ["agent/fulfillment"],
                }
            ],
        )
        warnings = unreferenced_script_warnings(plan)
        self.assertEqual(len(warnings), 1)
        self.assertIn("orphan-script", warnings[0])

    def test_scaffold_implements_new_scripts_and_keeps_existing(self):
        plan = _base_plan(
            harnesses=["claude-code"],
            scripts=[
                {
                    "name": "check-payment",
                    "description": "Verify payment status.",
                    "runtime": "python",
                    "input_schema": {"type": "object", "required": ["order_id"]},
                    "output_schema": {"type": "object", "required": ["paid"]},
                }
            ],
            gates=[
                {
                    "name": "require-paid-order",
                    "kind": "script",
                    "script": "check-payment",
                    "applies_to": ["agent/fulfillment"],
                }
            ],
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            calls = []

            def fake_run_agent(_gen, prompt, cwd, **_kwargs):
                calls.append(prompt)
                if "Implement the deterministic python script" in prompt:
                    script_file = Path(cwd) / ".awd-builder/canonical/scripts/check-payment/run.py"
                    script_file.write_text("# implemented\nprint('{\"paid\": true}')\n", encoding="utf-8")
                elif 'create one reusable agent named "fulfillment"' in prompt:
                    agent_file = Path(cwd) / ".awd-builder/canonical/agents/fulfillment.md"
                    agent_file.parent.mkdir(parents=True, exist_ok=True)
                    agent_file.write_text("---\nname: fulfillment\ndescription: Fulfill\n---\nBody\n", encoding="utf-8")
                elif 'workflow command named "/ship"' in prompt:
                    cmd_file = Path(cwd) / ".awd-builder/canonical/commands/ship.md"
                    cmd_file.parent.mkdir(parents=True, exist_ok=True)
                    cmd_file.write_text("---\ndescription: Ship\n---\nShip\n", encoding="utf-8")
                return 0, "", ""

            with (
                patch("awd_builder.scaffold.workflow.run_agent", side_effect=fake_run_agent),
                patch("awd_builder.scaffold.workflow.copy_missing_files", return_value=False),
                patch("awd_builder.scaffold.workflow.install_memory_files"),
            ):
                scaffold(plan, root, dry_run=False)

            script_content = (root / ".awd-builder/canonical/scripts/check-payment/run.py").read_text(encoding="utf-8")
            self.assertIn("# implemented", script_content)
            self.assertTrue(any("check-payment/run.py" in c for c in calls if "fulfillment" in c))

            # Re-scaffolding keeps the existing implemented script without calling run_agent for it again
            calls.clear()
            with (
                patch("awd_builder.scaffold.workflow.run_agent", side_effect=fake_run_agent),
                patch("awd_builder.scaffold.workflow.copy_missing_files", return_value=False),
                patch("awd_builder.scaffold.workflow.install_memory_files"),
            ):
                scaffold(plan, root, dry_run=False)
            self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
