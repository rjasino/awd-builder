"""CLI subcommand: awd-builder enhance."""

import sys
from pathlib import Path

from ...core.constants import PLAN_FILE
from ...core.errors import WorkflowError
from ...sync.enhance import enhance_component


def run(args):
    """Handle `awd-builder enhance`."""
    target = Path(args.path).resolve()
    try:
        enhance_component(
            target,
            file_arg=args.file,
            instructions_arg=args.instructions,
            workflow_plan_arg=args.workflow_plan,
            dry_run=args.dry_run,
        )
    except (WorkflowError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    return 0


def register(subparsers):
    """Register the `enhance` subcommand."""
    parser = subparsers.add_parser(
        "enhance",
        help="enhance one canonical workflow file from a Markdown plan, then sync harnesses",
    )
    parser.add_argument("path", nargs="?", default=".", help="project folder (default: current folder)")
    parser.add_argument(
        "--file",
        required=True,
        help="canonical file under .awd-builder/canonical/agents, skills, or commands",
    )
    parser.add_argument("--instructions", required=True, help="Markdown plan describing the requested enhancements")
    parser.add_argument("--workflow-plan", default=PLAN_FILE, help=f"workflow configuration file (default: {PLAN_FILE})")
    parser.add_argument("--dry-run", action="store_true", help="print the enhancement prompt without calling the generator or syncing")
    parser.set_defaults(func=run)
