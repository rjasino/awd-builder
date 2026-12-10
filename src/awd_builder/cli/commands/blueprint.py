"""CLI subcommand: awd-builder blueprint."""

import sys
from pathlib import Path

from ...core.errors import WorkflowError
from ...plan.loader import resolve_blueprint_file
from ...scaffold.blueprint_sync import sync_blueprint


def run_sync(args):
    """Handle `awd-builder blueprint sync`."""
    target = Path(args.path).resolve()
    try:
        plan_path = resolve_blueprint_file(target, args.plan)
        updated = sync_blueprint(
            target,
            plan_path=plan_path,
            extra_sop_files=args.sop_files,
            dry_run=args.dry_run,
            approve=args.approve,
        )
    except WorkflowError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    if args.dry_run:
        print("\nDry run complete. No files were changed.")
    elif updated:
        print(f"Updated {plan_path}")
    return 0


def register(subparsers):
    """Register the `blueprint` subcommand."""
    parser = subparsers.add_parser(
        "blueprint",
        help="reconcile Layer 1 SOP sources with a Layer 2 workflow blueprint",
    )
    actions = parser.add_subparsers(dest="action", required=True, metavar="action")

    sync_parser = actions.add_parser("sync", help="detect SOP changes and propose a blueprint diff")
    sync_parser.add_argument("path", nargs="?", default=".", help="project folder (default: current folder)")
    sync_parser.add_argument("--plan", default=None, help="blueprint or plan file, relative to project folder")
    sync_parser.add_argument(
        "--sop-file",
        action="append",
        dest="sop_files",
        help="additional SOP file to include in reconciliation (repeatable)",
    )
    sync_parser.add_argument("--approve", action="store_true", help="mark the updated blueprint as approved")
    sync_parser.add_argument("--dry-run", action="store_true", help="print the reconciliation prompt without writing")
    sync_parser.set_defaults(func=run_sync)
