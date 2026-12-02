"""Harness name normalization and active harness resolution."""

from .constants import AGENTS_DIR_HARNESSES, HARNESS_ALIASES
from .state import load_state


def normalize_harness_name(name):
    """Map CLI aliases (such as 'agy') to canonical harness names."""
    if not isinstance(name, str):
        return name
    cleaned = name.strip()
    return HARNESS_ALIASES.get(cleaned, cleaned)


def resolve_active_harness(target, harnesses, plan=None):
    """Determine the active harness from local state, plan default, or harness list."""
    state = load_state(target)
    active = state.get("active_harness")
    if isinstance(active, str):
        normalized = normalize_harness_name(active)
        if normalized in harnesses:
            return normalized
    if plan and plan.get("default_harness") is not None:
        normalized_default = normalize_harness_name(plan["default_harness"])
        if normalized_default in harnesses:
            return normalized_default
    return harnesses[0] if harnesses else None


def resolve_active_agents_harness(target, harnesses, plan=None):
    """Return the active harness responsible for shared `.agents/` outputs, if any."""
    active = resolve_active_harness(target, harnesses, plan)
    if active in AGENTS_DIR_HARNESSES:
        return active
    for harness in harnesses:
        if harness in AGENTS_DIR_HARNESSES:
            return harness
    return None
