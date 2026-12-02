"""Load and validate workflow plans."""

from ..core.fs import load_yaml
from .validation import validate_plan


def load_plan(path):
    """Load and validate a workflow plan YAML file."""
    plan = load_yaml(path)
    validate_plan(plan)
    return plan
