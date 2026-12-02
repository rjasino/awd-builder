"""CLI subcommand: awd-builder runs."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from ...core.constants import TRACE_FILE
from ...core.errors import WorkflowError
from ...core.trace import (
    RUN_STATUSES,
    append_trace_event,
    load_trace_events,
    summarize_trace_events,
)


def run_log(args: argparse.Namespace) -> int:
    """Handle `awd-builder runs log`."""
    target = Path(args.path).resolve()
    try:
        dest = append_trace_event(
            target,
            route=args.route,
            status=args.status,
            harness=args.harness,
            model=args.model,
            scripts_called=args.script or [],
            notes=args.notes,
        )
    except (WorkflowError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(f"Logged {args.status} event for {args.route} -> {dest}")
    return 0


def run_summary(args: argparse.Namespace) -> int:
    """Handle `awd-builder runs summary`."""
    target = Path(args.path).resolve()
    try:
        events = load_trace_events(target)
    except (WorkflowError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    summary = summarize_trace_events(events)
    if args.json:
        print(json.dumps(summary, indent=2))
        return 0
    if summary["total"] == 0:
        print(f"No run trace events found in {target / TRACE_FILE}")
        return 0

    print(f"Total runs: {summary['total']}")
    print("By status:")
    for status, count in sorted(summary["by_status"].items()):
        print(f"  {status}: {count}")
    if summary["by_route"]:
        print("By route:")
        for route, count in sorted(summary["by_route"].items()):
            print(f"  {route}: {count}")
    if summary["by_harness"]:
        print("By harness:")
        for harness, count in sorted(summary["by_harness"].items()):
            print(f"  {harness}: {count}")
    if summary["recent_failures"]:
        print("Recent non-pass events:")
        for event in summary["recent_failures"]:
            note = f" - {event['notes']}" if event.get("notes") else ""
            print(f"  [{event.get('status')}] {event.get('route')}{note}")
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    """Register the `runs` subcommand."""
    parser = subparsers.add_parser("runs", help="log and summarize workflow run traces")
    actions = parser.add_subparsers(dest="action", required=True, metavar="action")

    log_parser = actions.add_parser("log", help="append a run event to .awd-builder/runs/trace.jsonl")
    log_parser.add_argument("path", nargs="?", default=".", help="project folder (default: current folder)")
    log_parser.add_argument("--route", required=True, help="canonical route (e.g. agent/triage or command/process)")
    log_parser.add_argument("--status", required=True, choices=RUN_STATUSES, help="run outcome status")
    log_parser.add_argument("--harness", help="harness used for the run")
    log_parser.add_argument("--model", help="model used for the run")
    log_parser.add_argument("--script", action="append", default=[], help="script invoked (repeatable)")
    log_parser.add_argument("--notes", help="short note or failure reason")
    log_parser.set_defaults(func=run_log)

    summary_parser = actions.add_parser("summary", help="summarize recorded run trace events")
    summary_parser.add_argument("path", nargs="?", default=".", help="project folder (default: current folder)")
    summary_parser.add_argument("--json", action="store_true", help="output summary as JSON")
    summary_parser.set_defaults(func=run_summary)
