"""CLI subcommand: awd-builder enhance."""

import sys
from pathlib import Path

from ...core.constants import PLAN_FILE
from ...core.errors import WorkflowError
from ...scaffold.enhance import VALID_SCOPES, enhance_workflow


def run(args):
    """Handle `awd-builder enhance`."""
    target = Path(args.path).resolve()
    try:
        enhance_workflow(
            target,
            file_arg=getattr(args, "file", None),
            instructions_arg=getattr(args, "instructions", None),
            request_arg=getattr(args, "request", None),
            scope_arg=getattr(args, "scope", "auto"),
            blueprint_arg=getattr(args, "blueprint", None),
            sop_files=getattr(args, "sop_files", None),
            workflow_plan_arg=getattr(args, "workflow_plan", PLAN_FILE),
            approve=getattr(args, "approve", False),
            force=getattr(args, "force", False),
            prune=getattr(args, "prune", False),
            dry_run=getattr(args, "dry_run", False),
        )
    except (WorkflowError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    return 0


def register(subparsers):
    """Register the `enhance` subcommand."""
    parser = subparsers.add_parser(
        "enhance",
        help="enhance workflow across SOP/blueprint, workflow-plan, or canonical files, then sync harnesses",
    )
    parser.add_argument("path", nargs="?", default=".", help="project folder (default: current folder)")
    parser.add_argument(
        "--file",
        default=None,
        help="canonical file under .awd-builder/canonical/{agents,skills,commands,scripts,gates}",
    )
    parser.add_argument("--instructions", default=None, help="Markdown plan describing the requested enhancements")
    parser.add_argument("--request", default=None, help="inline enhancement description (alternative to --instructions)")
    parser.add_argument(
        "--scope",
        choices=VALID_SCOPES,
        default="auto",
        help="enhancement layer: auto (default), process (SOP/blueprint), plan (workflow-plan), or component",
    )
    parser.add_argument("--blueprint", default=None, help="blueprint file relative to project folder (default: blueprint.yaml)")
    parser.add_argument(
        "--sop-file",
        action="append",
        dest="sop_files",
        help="updated SOP file to include during process-level enhancement (repeatable)",
    )
    parser.add_argument("--workflow-plan", default=PLAN_FILE, help=f"workflow configuration file (default: {PLAN_FILE})")
    parser.add_argument("--approve", "--yes", action="store_true", dest="approve", help="apply proposed changes without interactive confirmation")
    parser.add_argument("--force", action="store_true", help="allow updating or pruning customized/manual canonical files")
    parser.add_argument("--prune", action="store_true", help="delete unchanged canonical files removed from workflow-plan.yaml")
    parser.add_argument("--dry-run", action="store_true", help="print the enhancement prompt without calling the generator or syncing")
    parser.set_defaults(func=run)
