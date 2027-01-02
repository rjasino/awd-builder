"""Data-driven trace extraction adapters for routing evals."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from typing import Any

from .cases import parse_route

_ROUTE_TOKEN = re.compile(r"^(agent|skill|command)/([a-z0-9]+(?:-[a-z0-9]+)*)$", re.IGNORECASE)


def _normalize_route_token(raw: str | None, kind_hint: str | None = None) -> str | None:
    if not raw or not isinstance(raw, str):
        return None
    cleaned = raw.strip().lower()
    if _ROUTE_TOKEN.fullmatch(cleaned):
        return cleaned
    if kind_hint in ("agent", "skill", "command") and re.fullmatch(
        r"[a-z0-9]+(?:-[a-z0-9]+)*", cleaned
    ):
        return f"{kind_hint}/{cleaned}"
    return None


def _extract_from_mapping(node: Any, observed: list[str]) -> None:
    """Recursively collect route-like tool/skill/command calls from decoded JSON events."""
    if isinstance(node, list):
        for item in node:
            _extract_from_mapping(item, observed)
        return
    if not isinstance(node, dict):
        return

    name = str(node.get("name") or node.get("tool") or "").strip().lower()
    args = node.get("arguments")
    if args is None:
        args = node.get("input")
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except json.JSONDecodeError:
            args = {}

    if isinstance(args, dict):
        for key, kind in (("skill", "skill"), ("agent", "agent"), ("command", "command")):
            if name in (key, f"invoke_{key}", f"use_{key}", "run_skill", "call_tool", "tool"):
                candidate = _normalize_route_token(args.get(key), kind)
                if candidate and candidate not in observed:
                    observed.append(candidate)
        if name in ("skill", "agent", "command") and isinstance(args.get("name"), str):
            candidate = _normalize_route_token(args.get("name"), name)
            if candidate and candidate not in observed:
                observed.append(candidate)

    for key in ("tool_use", "tool_calls", "item", "items", "message", "content", "event_data"):
        if key in node:
            _extract_from_mapping(node[key], observed)


def _extract_json_events(stdout: str) -> tuple[list[dict[str, Any]], list[str]]:
    """Parse JSON or JSONL lines from harness output and extract assistant text snippets."""
    events: list[dict[str, Any]] = []
    texts: list[str] = []
    stripped = stdout.strip()
    if not stripped:
        return events, texts

    try:
        parsed = json.loads(stripped)
        if isinstance(parsed, dict):
            events.append(parsed)
        elif isinstance(parsed, list):
            events.extend(item for item in parsed if isinstance(item, dict))
    except json.JSONDecodeError:
        for line in stdout.splitlines():
            line = line.strip()
            if not line.startswith("{"):
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict):
                events.append(obj)

    for event in events:
        if isinstance(event.get("text"), str):
            texts.append(event["text"])
        message = event.get("message")
        if isinstance(message, dict) and isinstance(message.get("content"), str):
            texts.append(message["content"])
        if isinstance(event.get("content"), str):
            texts.append(event["content"])
    return events, texts


def _extract_generic_json_trace(stdout: str) -> tuple[list[str], str | None]:
    events, texts = _extract_json_events(stdout)
    observed: list[str] = []
    for event in events:
        _extract_from_mapping(event, observed)
    text_source = "\n".join(texts) if texts else stdout
    reported = parse_route(text_source)
    return observed, reported


TRACE_ADAPTERS: dict[str, Callable[[str], tuple[list[str], str | None]]] = {
    "opencode": _extract_generic_json_trace,
    "claude-code": _extract_generic_json_trace,
    "codex": _extract_generic_json_trace,
    "antigravity": _extract_generic_json_trace,
}


def detect_route_from_output(
    harness: str,
    stdout: str,
    fallback_aliases: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Detect the invoked route, preferring trace tool/skill calls over self-reported text.

    Returns a dict with:
      - actual: canonical route or None
      - reported_route: canonical route from ROUTE: line or None
      - trace_route: canonical route from trace call or None
      - detection_source: 'trace', 'self-report', or 'none'
      - observed_calls: list of raw route IDs seen in the trace
      - mismatch_flagged: True when trace_route and reported_route both exist and disagree
    """
    aliases = fallback_aliases or {}
    adapter = TRACE_ADAPTERS.get(harness, _extract_generic_json_trace)
    observed_calls, raw_reported = adapter(stdout or "")

    reported_route = aliases.get(raw_reported, raw_reported) if raw_reported else None
    trace_route = None
    if observed_calls:
        raw_trace = observed_calls[-1]
        trace_route = aliases.get(raw_trace, raw_trace)

    mismatch_flagged = bool(
        trace_route is not None and reported_route is not None and trace_route != reported_route
    )

    if trace_route is not None:
        actual = trace_route
        detection_source = "trace"
    elif reported_route is not None:
        actual = reported_route
        detection_source = "self-report"
    else:
        actual = None
        detection_source = "none"

    return {
        "actual": actual,
        "reported_route": reported_route,
        "trace_route": trace_route,
        "detection_source": detection_source,
        "observed_calls": observed_calls,
        "mismatch_flagged": mismatch_flagged,
    }
