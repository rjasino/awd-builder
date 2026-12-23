"""Pure helpers for the enhance orchestrator."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ..core.constants import CANONICAL_ROOT
from ..core.errors import WorkflowError


def resolve_request_text(
    target: Path,
    *,
    instructions_arg: str | None,
    request_arg: str | None,
) -> tuple[str, str]:
    if instructions_arg and request_arg:
        raise WorkflowError("specify either --instructions or --request, not both")
    if instructions_arg:
        instructions_path = (target / instructions_arg).resolve()
        if not instructions_path.is_file():
            raise WorkflowError(f"enhancement plan not found: {instructions_path}")
        try:
            text = instructions_path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as error:
            raise WorkflowError(f"could not read enhancement plan {instructions_path}: {error}") from error
        if not text.strip():
            raise WorkflowError(f"enhancement plan is empty: {instructions_path}")
        return instructions_arg, text
    if request_arg and request_arg.strip():
        return "inline --request", request_arg.strip()
    raise WorkflowError("provide either --instructions <plan.md> or --request <description>")


def list_canonical_paths(target: Path) -> list[str]:
    root = target / CANONICAL_ROOT
    if not root.is_dir():
        return []
    return sorted(
        path.relative_to(target).as_posix()
        for path in root.rglob("*")
        if path.is_file()
    )


def plan_summary(plan: dict[str, Any]) -> str:
    lines = [f"name: {plan.get('name')}"]
    for key in ("agents", "skills", "commands", "scripts", "gates"):
        items = [str(item.get("name")) for item in (plan.get(key) or []) if isinstance(item, dict) and item.get("name")]
        lines.append(f"{key}: {', '.join(items) if items else '(none)'}")
    return "\n".join(lines)
