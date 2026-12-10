"""CLI subcommand: awd-builder sync."""

import sys
from pathlib import Path

from ...core.constants import APP_PLAN_FILE, PLAN_FILE
from ...core.errors import WorkflowError
from ...core.harnesses import resolve_active_agents_harness
from ...plan.exclusions import workflow_harnesses, workflow_sync_exclusions
from ...plan.loader import load_plan, resolve_plan_file
from ...scaffold.app import app_harnesses, load_app_plan
from ...sync.capabilities import format_capability_report
from ...sync.engine import ensure_canonical_layout, ensure_plan_folders, sync_workflow
from ...sync.manifest import SYNC_MANIFEST, load_manifest, manifest_outputs
from ...sync.outputs import build_outputs


def run(args):
    """Handle `awd-builder sync`."""
    target = Path(args.path).resolve()
    try:
        plan_arg = args.plan
        plan_path = resolve_plan_file(target, plan_arg)
        if plan_arg and Path(plan_arg).name == APP_PLAN_FILE:
            plan = load_app_plan(plan_path)
            harnesses = app_harnesses(plan)
            if not harnesses:
                raise WorkflowError("this app plan uses a custom Spec Kit integration without an awd-builder sync adapter")
            active_agents_harness = resolve_active_agents_harness(target, harnesses)
            exclusions = workflow_sync_exclusions(plan)
        else:
            plan = load_plan(plan_path)
            harnesses = workflow_harnesses(plan)
            active_agents_harness = resolve_active_agents_harness(target, harnesses, plan)
            exclusions = workflow_sync_exclusions(plan)
        if args.dry_run:
            ensure_plan_folders(target, plan.get("folders") or [], dry_run=True)
            ensure_canonical_layout(target, dry_run=True, exclusions=exclusions)
            outputs, warnings = build_outputs(
                target,
                harnesses,
                active_agents_harness=active_agents_harness,
                exclusions=exclusions,
            )
            if args.reset:
                managed_outputs = manifest_outputs(target, load_manifest(target / SYNC_MANIFEST))
                print(f"Would reset {len(managed_outputs)} manifest-tracked output path(s):")
                for relative, destination in managed_outputs:
                    missing = " (already missing)" if not destination.exists() and not destination.is_symlink() else ""
                    print(f"  {relative}{missing}")
            print(f"Would sync {len(outputs)} file(s) for: {', '.join(harnesses)}")
            report = format_capability_report(harnesses, plan=plan)
            if report:
                print(report)
            for warning in dict.fromkeys(warnings):
                print(f"  warning: {warning}")
            return 0
        report = format_capability_report(harnesses, plan=plan)
        if report:
            print(report)
        ensure_plan_folders(target, plan.get("folders") or [], dry_run=False)
        sync_workflow(
            target,
            harnesses,
            force=args.force,
            reset=args.reset,
            active_agents_harness=active_agents_harness,
            exclusions=exclusions,
        )
    except (WorkflowError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    return 0


def register(subparsers):
    """Register the `sync` subcommand."""
    parser = subparsers.add_parser("sync", help="sync canonical .awd-builder/canonical workflow files to selected harnesses")
    parser.add_argument("path", nargs="?", default=".", help="project folder (default: current folder)")
    parser.add_argument("--plan", default=None, help="workflow plan file (use app-workflow-plan.yaml for app plans)")
    parser.add_argument("--force", action="store_true", help="overwrite unmanaged or locally modified target files")
    parser.add_argument("--dry-run", action="store_true", help="show planned sync outputs without changing files")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="remove manifest-tracked outputs, then regenerate from canonical files",
    )
    parser.set_defaults(func=run)
