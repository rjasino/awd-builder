"""Load and validate workflow plans and SOP blueprints."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ..core.constants import BLUEPRINT_FILE, PLAN_FILE
from ..core.errors import WorkflowError
from ..core.fs import load_yaml
from .model import Plan, normalize_plan
from .validation import check_safe_relative_file, validate_blueprint, validate_plan


def resolve_plan_file(target: Path | str, plan_arg: str | None = None) -> Path:
    """Resolve the workflow plan file, defaulting to workflow-plan.yaml."""
    target = Path(target)
    if plan_arg:
        return target / plan_arg
    return target / PLAN_FILE


def resolve_blueprint_file(target: Path | str, blueprint_arg: str | None = None) -> Path:
    """Resolve the SOP blueprint file, defaulting to blueprint.yaml."""
    target = Path(target)
    if blueprint_arg:
        check_safe_relative_file(blueprint_arg, "blueprint")
        return target / blueprint_arg
    return target / BLUEPRINT_FILE


def load_plan(path: Path | str) -> dict[str, Any]:
    """Load and validate a workflow plan YAML file."""
    plan_path = Path(path)
    if not plan_path.is_file() and plan_path.name == PLAN_FILE and (plan_path.parent / BLUEPRINT_FILE).is_file():
        raise WorkflowError(
            f"{PLAN_FILE} not found in {plan_path.parent}; "
            f"run `awd-builder scaffold init` to generate it from {BLUEPRINT_FILE}"
        )
    plan = load_yaml(plan_path)
    validate_plan(plan)
    return plan


def load_normalized_plan(path: Path | str) -> Plan:
    """Load, validate, and normalize an app or workflow plan by its content."""
    plan_path = Path(path)
    if not plan_path.is_file() and plan_path.name == PLAN_FILE and (plan_path.parent / BLUEPRINT_FILE).is_file():
        raise WorkflowError(
            f"{PLAN_FILE} not found in {plan_path.parent}; "
            f"run `awd-builder scaffold init` to generate it from {BLUEPRINT_FILE}"
        )
    raw = load_yaml(plan_path)
    return normalize_plan(raw, plan_path)


def load_blueprint(path: Path | str) -> dict[str, Any]:
    """Load and validate an SOP blueprint YAML file."""
    blueprint = load_yaml(path)
    validate_blueprint(blueprint)
    return blueprint
