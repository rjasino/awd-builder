"""CLI subcommand: awd-builder switch."""

import sys
from pathlib import Path

from ...core.constants import (
    AGENTS_DIR_HARNESSES,
    APP_PLAN_FILE,
    MEMORY_GITIGNORE,
    PLAN_FILE,
    STATE_GITIGNORE,
    WORKFLOW_HARNESS_NAMES,
)
from ...core.errors import WorkflowError
from ...core.fs import ensure_gitignore_rules
from ...core.harnesses import normalize_harness_name, resolve_active_agents_harness
from ...core.state import save_state
from ...plan.exclusions import workflow_harnesses, workflow_sync_exclusions
from ...plan.loader import load_plan, resolve_plan_file
from ...scaffold.app import app_harnesses, load_app_plan
from ...sync.capabilities import format_capability_report
from ...sync.engine import ensure_canonical_layout, sync_workflow
from ...sync.outputs import build_outputs


def run(args):
    """Handle `awd-builder switch`."""
    target = Path(args.path).resolve()
    harness = normalize_harness_name(args.harness)
    try:
        plan_arg = args.plan
        plan_path = resolve_plan_file(target, plan_arg)
        if plan_arg and Path(plan_arg).name == APP_PLAN_FILE:
            plan = load_app_plan(plan_path)
            harnesses = app_harnesses(plan)
            if not harnesses:
                raise WorkflowError("this app plan uses a custom Spec Kit integration without an awd-builder sync adapter")
            exclusions = workflow_sync_exclusions(plan)
        else:
            plan = load_plan(plan_path)
            harnesses = workflow_harnesses(plan)
            exclusions = workflow_sync_exclusions(plan)

        if harness not in harnesses:
            raise WorkflowError(
                f"harness '{harness}' is not in {args.plan} harnesses: {', '.join(harnesses)}"
            )

        if args.dry_run:
            ensure_canonical_layout(target, dry_run=True, exclusions=exclusions)
            active_agents = (
                harness
                if harness in AGENTS_DIR_HARNESSES
                else resolve_active_agents_harness(target, harnesses, plan)
            )
            outputs, warnings = build_outputs(
                target,
                harnesses,
                active_agents_harness=active_agents,
                exclusions=exclusions,
            )
            print(f"Would switch active harness to {harness}")
            print(f"Would sync {len(outputs)} file(s) for: {', '.join(harnesses)}")
            report = format_capability_report(harnesses, plan=plan)
            if report:
                print(report)
            for warning in dict.fromkeys(warnings):
                print(f"  warning: {warning}")
            return 0

        ensure_canonical_layout(target, exclusions=exclusions)
        ensure_gitignore_rules(
            target,
            (
                ("# Private awd-builder workflow memory", MEMORY_GITIGNORE),
                ("# Local awd-builder active harness state", STATE_GITIGNORE),
            ),
        )
        save_state(target, {"active_harness": harness})
        active_agents = (
            harness
            if harness in AGENTS_DIR_HARNESSES
            else resolve_active_agents_harness(target, harnesses, plan)
        )
        print(f"Switched active harness to {harness}")
        report = format_capability_report(harnesses, plan=plan)
        if report:
            print(report)
        sync_workflow(
            target,
            harnesses,
            force=args.force,
            reset=True,
            active_agents_harness=active_agents,
            exclusions=exclusions,
        )
    except (WorkflowError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    return 0


def register(subparsers):
    """Register the `switch` subcommand."""
    parser = subparsers.add_parser(
        "switch",
        help="switch the active harness for shared `.agents/` outputs and re-sync",
    )
    parser.add_argument(
        "harness",
        type=normalize_harness_name,
        choices=WORKFLOW_HARNESS_NAMES,
        help="target harness (use 'antigravity' or 'agy' for Google Antigravity)",
    )
    parser.add_argument("path", nargs="?", default=".", help="project folder (default: current folder)")
    parser.add_argument("--plan", default=None, help="workflow plan file (use app-workflow-plan.yaml for app plans)")
    parser.add_argument("--force", action="store_true", help="overwrite unmanaged or locally modified target files")
    parser.add_argument("--dry-run", action="store_true", help="show planned switch and sync outputs without changing files")
    parser.set_defaults(func=run)
