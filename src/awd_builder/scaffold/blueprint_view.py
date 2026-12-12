"""Human-readable rendering for SOP workflow blueprints."""

from __future__ import annotations

from typing import Any

from ..core.terminal import question_label, section_header, warning_header


def format_blueprint(plan: dict[str, Any], *, use_color: bool = False) -> str:
    """Render a domain-readable summary of an SOP workflow blueprint."""
    sop = plan.get("sop") or {}
    lines = [
        section_header(
            f"Workflow Blueprint: {plan.get('name', 'unnamed')}", enabled=use_color
        ),
        f"Summary: {sop.get('summary', '')}",
        f"Trigger: {sop.get('trigger', '')}",
    ]
    actors = sop.get("actors") or []
    if actors:
        lines.append(f"Actors: {', '.join(actors)}")
    open_questions = sop.get("open_questions") or []
    if open_questions:
        lines.append(warning_header("Open Questions:", enabled=use_color))
        for idx, question in enumerate(open_questions, start=1):
            lines.append(f"  {idx}. {question}")
    lines.append(section_header("Steps:", enabled=use_color))
    for idx, step in enumerate(sop.get("steps") or [], start=1):
        step_badge = question_label(f"{idx}. [{step['id']}]", enabled=use_color)
        lines.append(f"  {step_badge} {step['title']}")
        lines.append(f"     Responsibility: {step['responsibility']}")
        if step.get("inputs"):
            lines.append(f"     Inputs: {', '.join(step['inputs'])}")
        if step.get("outputs"):
            lines.append(f"     Outputs: {', '.join(step['outputs'])}")
        if step.get("exceptions"):
            lines.append(f"     Exceptions: {'; '.join(step['exceptions'])}")
        if step.get("approvals"):
            lines.append(f"     Approvals: {'; '.join(step['approvals'])}")
        mapping = step.get("mapping") or {}
        pieces = [f"{k}={','.join(v)}" for k, v in mapping.items() if v]
        mode = "agent" if step.get("agent_required", True) else "agentless"
        lines.append(f"     Pieces ({mode}): {', '.join(pieces) if pieces else 'none'}")
        if step.get("rationale"):
            lines.append(f"     Rationale: {step['rationale']}")
    return "\n".join(lines)
