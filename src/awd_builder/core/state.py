"""Local runtime state persistence (.awd-builder/state.json)."""

import json
from pathlib import Path

from .constants import STATE_FILE
from .errors import WorkflowError


def load_state(target):
    """Load local awd-builder runtime state from .awd-builder/state.json."""
    path = Path(target) / STATE_FILE
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise WorkflowError(f"could not read state file {path}: {error}") from error
    if not isinstance(data, dict):
        raise WorkflowError(f"invalid state file: {path}")
    return data


def save_state(target, state):
    """Persist local awd-builder runtime state to .awd-builder/state.json."""
    path = Path(target) / STATE_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
