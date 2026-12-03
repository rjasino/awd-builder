"""Routing eval case loading and output route parsing."""

import re

from ..core.errors import WorkflowError
from ..core.fs import load_yaml

EXPECTED_PATTERN = re.compile(r"^(?:(agent|skill|command)/([a-z0-9]+(?:-[a-z0-9]+)*)|none)$")
ROUTE_PATTERN = re.compile(
    r"ROUTE:\s*(?:(agent|skill|command)/([a-z0-9]+(?:-[a-z0-9]+)*)|(none))",
    re.IGNORECASE,
)


def fallback_route_aliases(inventory):
    """Map fallback skill names (`skill/awd-<kind>-<name>`) to canonical routes."""
    aliases = {}
    for item in inventory:
        kind = item["kind"]
        if kind in ("agent", "command"):
            fallback = f"skill/awd-{kind}-{item['name']}"
            aliases[fallback] = f"{kind}/{item['name']}"
    return aliases


def load_cases(evals_path, inventory):
    """Load and validate routing eval cases from YAML."""
    data = load_yaml(evals_path)
    cases = data.get("cases") if isinstance(data, dict) else None
    if not isinstance(cases, list) or not cases:
        raise WorkflowError(f"{evals_path} needs a non-empty 'cases' list")

    known = {f"{item['kind']}/{item['name']}" for item in inventory}
    aliases = fallback_route_aliases(inventory)
    ids = set()
    loaded = []
    for case in cases:
        if not isinstance(case, dict):
            raise WorkflowError("every case must be a mapping with 'id', 'prompt' and 'expected'")
        case_id = str(case.get("id") or "").strip()
        prompt = str(case.get("prompt") or "").strip()
        expected = str(case.get("expected") or "").strip().lower()
        if not case_id:
            raise WorkflowError("every case needs an 'id'")
        if case_id in ids:
            raise WorkflowError(f"duplicate case id '{case_id}'")
        ids.add(case_id)
        if not prompt:
            raise WorkflowError(f"case '{case_id}' needs a 'prompt'")
        if not EXPECTED_PATTERN.match(expected):
            raise WorkflowError(
                f"case '{case_id}': 'expected' must be agent/<name>, skill/<name>, "
                "command/<name>, or none"
            )
        expected = aliases.get(expected, expected)
        if expected != "none" and expected not in known:
            raise WorkflowError(
                f"case '{case_id}': '{expected}' is not available in the eval catalog "
                "(it is missing or excluded by workflow-plan.yaml 'evals.exclude')"
            )
        loaded.append({"id": case_id, "prompt": prompt, "expected": expected})
    return loaded


def parse_route(output):
    """Extract the final `ROUTE: ...` line from an agent's output."""
    matches = list(ROUTE_PATTERN.finditer(output))
    if not matches:
        return None
    last = matches[-1]
    if last.group(3):
        return "none"
    return f"{last.group(1).lower()}/{last.group(2).lower()}"
