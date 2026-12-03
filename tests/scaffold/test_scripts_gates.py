"""Tests for deterministic scripts and gates (validation, scaffolding, execution, and sync)."""

import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from awd_builder.core.errors import WorkflowError
from awd_builder.plan.validation import validate_plan
from awd_builder.scaffold.scripts import run_script_with_schema, scaffold_scripts_and_gates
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
            self.assertIn("python .awd-builder/canonical/scripts/check-payment/run.py", claude_agent)
            self.assertIn("## Mandatory Gates", codex_cmd)
            self.assertTrue(
                any("codex: gate 'require-paid-order' on agent/fulfillment relies on prompt-level enforcement" in w for w in warnings)
            )


if __name__ == "__main__":
    unittest.main()
