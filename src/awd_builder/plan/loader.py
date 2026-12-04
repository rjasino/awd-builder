"""Load and validate workflow plans."""

from pathlib import Path

from ..core.constants import BLUEPRINT_FILE, PLAN_FILE
from ..core.fs import load_yaml
from .validation import validate_plan


def resolve_plan_file(target, plan_arg=None):
    """Resolve the workflow plan file, preferring blueprint.yaml over workflow-plan.yaml."""
    target = Path(target)
    if plan_arg:
        return target / plan_arg
    blueprint = target / BLUEPRINT_FILE
    if blueprint.is_file():
        return blueprint
    return target / PLAN_FILE


def load_plan(path):
    """Load and validate a workflow plan YAML file."""
    plan = load_yaml(path)
    validate_plan(plan)
    return plan
