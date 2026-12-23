"""Normalized Plan model and content-based plan kind detection."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..core.constants import APP_PLAN_FILE
from ..core.errors import WorkflowError
from .exclusions import workflow_generator, workflow_harnesses, workflow_sync_exclusions

_APP_ONLY_KEYS = frozenset({"integration", "extensions", "specify_options"})
_WORKFLOW_ONLY_KEYS = frozenset(
    {
        "generator",
        "tool",
        "agents",
        "skills",
        "commands",
        "scripts",
        "gates",
        "sop",
        "evals",
        "external_skills",
        "model",
        "generator_model",
        "script_runtime",
        "blueprint",
    }
)


@dataclass(frozen=True)
class Plan:
    """Normalized representation of an app or workflow plan."""

    kind: str
    path: Path
    harnesses: tuple[str, ...]
    exclusions: tuple[str, ...]
    generator: str | None
    generator_model: str | None
    raw: dict[str, Any]


def resolve_generator_model(plan: dict[str, Any]) -> str | None:
    """Return generator_model (accepting legacy `model`), rejecting conflicting values."""
    has_model = plan.get("model") is not None
    has_gen_model = plan.get("generator_model") is not None
    if has_model and has_gen_model and plan["model"] != plan["generator_model"]:
        raise WorkflowError(
            "plan specifies both 'model' and 'generator_model' with different values; "
            "use only one or make them match"
        )
    if has_gen_model:
        return plan["generator_model"]
    if has_model:
        return plan["model"]
    return None


def detect_plan_kind(raw: dict[str, Any], path: Path | None = None) -> str:
    """Infer plan kind ('app' or 'workflow') from plan content, falling back to file name."""
    if isinstance(raw, dict):
        explicit = raw.get("kind")
        if explicit in ("app", "workflow"):
            return explicit
        keys = set(raw.keys())
        if keys & _APP_ONLY_KEYS:
            return "app"
        if keys & _WORKFLOW_ONLY_KEYS:
            return "workflow"
    if path is not None and path.name == APP_PLAN_FILE:
        return "app"
    return "workflow"


def _normalize_legacy_fields(
    raw: dict[str, Any], kind: str
) -> tuple[tuple[str, ...], str | None, str | None]:
    """Isolate legacy `tool`/`integration`/`model` resolution into one place."""
    if kind == "app":
        from ..scaffold.app import app_harnesses

        return tuple(app_harnesses(raw)), None, None
    return (
        tuple(workflow_harnesses(raw)),
        workflow_generator(raw),
        resolve_generator_model(raw),
    )


def normalize_plan(raw: dict[str, Any], path: Path | str) -> Plan:
    """Validate and normalize a parsed app or workflow plan mapping."""
    plan_path = Path(path)
    kind = detect_plan_kind(raw, plan_path)
    if kind == "app":
        from ..scaffold.app import validate_app_plan

        validate_app_plan(raw)
    else:
        from .validation import validate_plan

        validate_plan(raw)

    harnesses, generator, generator_model = _normalize_legacy_fields(raw, kind)
    exclusions = tuple(workflow_sync_exclusions(raw))
    return Plan(
        kind=kind,
        path=plan_path,
        harnesses=harnesses,
        exclusions=exclusions,
        generator=generator,
        generator_model=generator_model,
        raw=raw,
    )
