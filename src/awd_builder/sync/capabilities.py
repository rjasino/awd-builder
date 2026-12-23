"""Data-driven harness capability evaluation and pre-publication reporting."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from ..core.constants import HARNESS_CAPABILITIES


def _active_controls(plan: dict[str, Any] | None, gates: Iterable[dict[str, Any]] | None) -> list[str]:
    controls = ["agents", "skills", "commands"]
    gate_list = list(gates or [])
    if plan:
        if plan.get("scripts") or any(g.get("kind") == "script" for g in (plan.get("gates") or [])):
            controls.append("script_gates")
        if any(g.get("kind") == "approval" for g in (plan.get("gates") or [])):
            controls.append("approval_gates")
    if any(g.get("kind") == "script" for g in gate_list) and "script_gates" not in controls:
        controls.append("script_gates")
    if any(g.get("kind") == "approval" for g in gate_list) and "approval_gates" not in controls:
        controls.append("approval_gates")
    return controls


def evaluate_harness_capabilities(
    harnesses: Iterable[str],
    *,
    plan: dict[str, Any] | None = None,
    gates: Iterable[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Return capability profiles for each selected harness and relevant workflow controls."""
    controls = _active_controls(plan, gates)
    results = []
    for harness in harnesses:
        profile = HARNESS_CAPABILITIES.get(harness) or {}
        control_levels = {ctrl: profile.get(ctrl, "unsupported") for ctrl in controls}
        limitations = [
            f"{ctrl}={level}"
            for ctrl, level in control_levels.items()
            if level != "native"
        ]
        results.append(
            {
                "harness": harness,
                "controls": control_levels,
                "limitations": limitations,
                "notes": profile.get("notes", ""),
            }
        )
    return results


def format_capability_report(
    harnesses: Iterable[str],
    *,
    plan: dict[str, Any] | None = None,
    gates: Iterable[dict[str, Any]] | None = None,
) -> str:
    """Format a human-readable pre-publication capability report for selected harnesses."""
    findings = evaluate_harness_capabilities(harnesses, plan=plan, gates=gates)
    if not findings:
        return ""
    lines = ["Capability report:"]
    for entry in findings:
        controls_summary = []
        for ctrl, level in entry["controls"].items():
            label = "instruction (prompt-only)" if level == "instruction" else level
            controls_summary.append(f"{ctrl}={label}")
        lines.append(f"  {entry['harness']}: {', '.join(controls_summary)}")
        if entry["limitations"] and entry["notes"]:
            lines.append(f"    note: {entry['notes']}")
    return "\n".join(lines)
