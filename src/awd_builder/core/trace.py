"""Lightweight append-only JSONL run trace for workflow executions."""

from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .constants import TRACE_FILE
from .errors import WorkflowError

RUN_STATUSES = ("pass", "blocked", "fail", "escalated")


def append_trace_event(
    target: Path | str,
    *,
    route: str,
    status: str,
    harness: str | None = None,
    model: str | None = None,
    scripts_called: list[str] | tuple[str, ...] | None = None,
    gate_results: dict[str, Any] | None = None,
    sop_step: str | None = None,
    notes: str | None = None,
    trace_file: str = TRACE_FILE,
) -> Path:
    """Append one structured workflow execution event to the JSONL run trace."""
    if not route or not isinstance(route, str):
        raise WorkflowError("trace event requires a non-empty 'route'")
    if status not in RUN_STATUSES:
        raise WorkflowError(f"trace status must be one of: {', '.join(RUN_STATUSES)}")

    event = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "route": route,
        "status": status,
        "harness": harness,
        "model": model,
        "scripts_called": list(scripts_called or []),
        "gate_results": dict(gate_results or {}),
        "sop_step": sop_step,
        "notes": notes,
    }
    path = Path(target) / trace_file
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event) + "\n")
    return path


def load_trace_events(target: Path | str, *, trace_file: str = TRACE_FILE) -> list[dict[str, Any]]:
    """Load all events from the JSONL run trace, returning [] if absent."""
    path = Path(target) / trace_file
    if not path.is_file():
        return []
    events = []
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        stripped = line.strip()
        if not stripped:
            continue
        try:
            item = json.loads(stripped)
        except json.JSONDecodeError as error:
            raise WorkflowError(f"invalid JSON in {path} line {lineno}: {error}") from error
        if not isinstance(item, dict):
            raise WorkflowError(f"expected JSON object in {path} line {lineno}")
        events.append(item)
    return events


def summarize_trace_events(events: list[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate counts and recent failures/blocks from trace events."""
    by_status = Counter()
    by_route = Counter()
    by_harness = Counter()
    recent_failures = []

    for event in events:
        status = event.get("status", "unknown")
        by_status[status] += 1
        if event.get("route"):
            by_route[event["route"]] += 1
        if event.get("harness"):
            by_harness[event["harness"]] += 1
        if status in ("fail", "blocked", "escalated"):
            recent_failures.append(event)

    return {
        "total": len(events),
        "by_status": dict(by_status),
        "by_route": dict(by_route),
        "by_harness": dict(by_harness),
        "recent_failures": recent_failures[-10:],
    }
