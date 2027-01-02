"""Routing eval case loading, validation, safe appending, promotion, and route parsing."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

from ..core.constants import EVAL_CASE_STATUSES, EVAL_CASE_TYPES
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


def _normalize_must_not(case_id: str, raw: Any, aliases: dict[str, str], expected: str) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, str):
        items = [raw]
    elif isinstance(raw, list) and all(isinstance(x, str) for x in raw):
        items = raw
    else:
        raise WorkflowError(f"case '{case_id}': 'must_not' must be a route string or list of route strings")
    result: list[str] = []
    for item in items:
        route = item.strip().lower()
        if not EXPECTED_PATTERN.match(route) or route == "none":
            raise WorkflowError(
                f"case '{case_id}': 'must_not' entry '{item}' must be agent/<name>, skill/<name>, or command/<name>"
            )
        route = aliases.get(route, route)
        if route == expected:
            raise WorkflowError(
                f"case '{case_id}': 'must_not' must not include expected route '{expected}'"
            )
        if route not in result:
            result.append(route)
    return result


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
        raw_expected = case.get("expected")
        raw_expect = case.get("expect")
        if raw_expected is not None and raw_expect is not None:
            exp_a = str(raw_expected).strip().lower()
            exp_b = str(raw_expect).strip().lower()
            if aliases.get(exp_a, exp_a) != aliases.get(exp_b, exp_b):
                raise WorkflowError(
                    f"case '{case_id}': 'expected' ({exp_a}) and 'expect' ({exp_b}) disagree"
                )
            expected = exp_a
        else:
            expected = str(raw_expected if raw_expected is not None else (raw_expect or "")).strip().lower()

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

        raw_route = case.get("route")
        if raw_route is None:
            route = expected
        else:
            route = str(raw_route).strip().lower()
            if not EXPECTED_PATTERN.match(route):
                raise WorkflowError(
                    f"case '{case_id}': 'route' must be agent/<name>, skill/<name>, "
                    "command/<name>, or none"
                )
            route = aliases.get(route, route)
            if route != "none" and route not in known:
                raise WorkflowError(
                    f"case '{case_id}': '{route}' is not available in the eval catalog "
                    "(it is missing or excluded by workflow-plan.yaml 'evals.exclude')"
                )

        raw_type = case.get("type")
        if raw_type is None:
            case_type = "none" if expected == "none" else "positive"
        else:
            case_type = str(raw_type).strip().lower()
            if case_type not in EVAL_CASE_TYPES:
                raise WorkflowError(
                    f"case '{case_id}': 'type' must be one of {', '.join(EVAL_CASE_TYPES)}"
                )

        raw_critical = case.get("critical", False)
        if not isinstance(raw_critical, bool):
            raise WorkflowError(f"case '{case_id}': 'critical' must be a boolean (true or false)")

        must_not = _normalize_must_not(case_id, case.get("must_not"), aliases, expected)

        raw_status = case.get("status", "approved")
        if not isinstance(raw_status, str) or raw_status.strip().lower() not in EVAL_CASE_STATUSES:
            raise WorkflowError(
                f"case '{case_id}': 'status' must be one of {', '.join(EVAL_CASE_STATUSES)}"
            )
        status = raw_status.strip().lower()

        loaded.append({
            "id": case_id,
            "prompt": prompt,
            "expected": expected,
            "route": route,
            "type": case_type,
            "critical": raw_critical,
            "must_not": must_not,
            "status": status,
        })
    return loaded


def _load_raw_cases(path: Path) -> list[dict[str, Any]]:
    data = load_yaml(path)
    cases = data.get("cases") if isinstance(data, dict) else None
    if not isinstance(cases, list):
        raise WorkflowError(f"{path} needs a 'cases' list")
    return [dict(item) for item in cases if isinstance(item, dict)]


def _write_raw_cases(path: Path, cases: list[dict[str, Any]]) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        text = yaml.safe_dump({"cases": cases}, sort_keys=False, allow_unicode=True)
        path.write_text(text, encoding="utf-8")
    except OSError as error:
        raise WorkflowError(f"could not write eval cases to {path}: {error}") from error


def mark_cases_proposed(path: Path) -> None:
    """Mark all raw cases as proposed, preserving their other fields."""
    cases = _load_raw_cases(path)
    for case in cases:
        case["status"] = "proposed"
    _write_raw_cases(path, cases)


def append_proposed_cases(target_path: Path, generated_path: Path, inventory) -> tuple[int, int]:
    """Append newly generated unique cases as `status: proposed` without altering existing cases.

    Returns (added_count, skipped_count).
    """
    existing_raw = _load_raw_cases(target_path) if target_path.is_file() else []
    existing_ids = {str(item.get("id") or "").strip() for item in existing_raw}
    # Validate generated cases against current inventory
    validated = load_cases(generated_path, inventory)
    generated_raw = _load_raw_cases(generated_path)
    valid_ids = {item["id"] for item in validated}

    added = 0
    skipped = 0
    for item in generated_raw:
        case_id = str(item.get("id") or "").strip()
        if case_id not in valid_ids:
            continue
        if case_id in existing_ids:
            skipped += 1
            continue
        entry = dict(item)
        entry["status"] = "proposed"
        existing_raw.append(entry)
        existing_ids.add(case_id)
        added += 1

    if added:
        _write_raw_cases(target_path, existing_raw)
    return added, skipped


def promote_cases(
    from_path: Path,
    to_path: Path,
    case_ids: list[str],
    inventory,
    *,
    dry_run: bool = False,
) -> list[dict[str, Any]]:
    """Promote selected case IDs from `from_path` into `to_path` with `status: approved`."""
    if not case_ids:
        raise WorkflowError("specify at least one case ID to promote")
    if not from_path.is_file():
        raise WorkflowError(f"source eval file not found: {from_path}")

    # Validate both files when present
    load_cases(from_path, inventory)
    source_raw = _load_raw_cases(from_path)
    source_by_id = {str(item.get("id") or "").strip(): item for item in source_raw}

    target_raw = _load_raw_cases(to_path) if to_path.is_file() else []
    target_ids = {str(item.get("id") or "").strip() for item in target_raw}

    promoted: list[dict[str, Any]] = []
    seen_req: set[str] = set()
    for raw_id in case_ids:
        case_id = raw_id.strip()
        if case_id in seen_req:
            continue
        seen_req.add(case_id)
        if case_id not in source_by_id:
            raise WorkflowError(f"case '{case_id}' was not found in {from_path}")
        if case_id in target_ids:
            raise WorkflowError(
                f"case '{case_id}' already exists in {to_path}; rename it before promoting"
            )
        entry = dict(source_by_id[case_id])
        entry["status"] = "approved"
        promoted.append(entry)
        target_ids.add(case_id)

    if not dry_run:
        target_raw.extend(promoted)
        _write_raw_cases(to_path, target_raw)
        promoted_ids = {str(item.get("id") or "").strip() for item in promoted}
        remaining_source = [
            item for item in source_raw if str(item.get("id") or "").strip() not in promoted_ids
        ]
        _write_raw_cases(from_path, remaining_source)
    return promoted


def parse_route(output):
    """Extract the final `ROUTE: ...` line from an agent's output."""
    matches = list(ROUTE_PATTERN.finditer(output))
    if not matches:
        return None
    last = matches[-1]
    if last.group(3):
        return "none"
    return f"{last.group(1).lower()}/{last.group(2).lower()}"
