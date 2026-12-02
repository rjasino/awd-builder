"""CLI subcommand: awd-builder overrides."""

import sys
from pathlib import Path

from ...core.constants import WORKFLOW_HARNESS_NAMES
from ...core.errors import WorkflowError
from ...core.harnesses import normalize_harness_name
from ...sync.overrides import init_agent_override


def init(args):
    """Handle `awd-builder overrides`."""
    target = Path(args.path).resolve()
    harness = normalize_harness_name(args.harness)
    try:
        destination = init_agent_override(target, harness, args.agent)
    except (WorkflowError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    print(f"created {destination}")
    return 0


def register(subparsers):
    """Register the `overrides` subcommand."""
    parser = subparsers.add_parser("overrides", help="create a starter harness-specific agent metadata override")
    parser.add_argument(
        "--harness",
        required=True,
        type=normalize_harness_name,
        choices=WORKFLOW_HARNESS_NAMES,
        help="target harness (use 'antigravity' or 'agy' for Google Antigravity)",
    )
    parser.add_argument("--agent", required=True, help="canonical agent name (from .awd-builder/canonical/agents)")
    parser.set_defaults(func=init, path=".")
