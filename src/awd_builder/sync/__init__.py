"""Canonical workflow component syncing to selected agent harnesses."""

import sys
from pathlib import Path

from ..core.constants import APP_PLAN_FILE, PLAN_FILE
from ..core.errors import WorkflowError
from ..core.harnesses import resolve_active_agents_harness
from ..plan.exclusions import workflow_harnesses, workflow_sync_exclusions
from ..plan.loader import load_plan
from .engine import ensure_canonical_layout, sync_workflow
from .manifest import (
    SYNC_MANIFEST,
    adopt_existing_files,
    load_manifest,
    manifest_outputs,
)
from .manifest import load_manifest as _load_manifest
from .markdown import component_name as _component_name
from .markdown import (
    markdown_parts,
    toml_key,
    toml_value,
    yaml_frontmatter,
)
from .markdown import markdown_parts as _markdown_parts
from .outputs import SPEC_KIT_INTEGRATIONS, build_outputs


def run(args):
    target = Path(args.path).resolve()
    try:
        plan_path = target / args.plan
        if Path(args.plan).name == APP_PLAN_FILE:
            from ..app import app_harnesses, load_app_plan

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
            for warning in dict.fromkeys(warnings):
                print(f"  warning: {warning}")
            return 0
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
    parser = subparsers.add_parser("sync", help="sync canonical .awd-builder/canonical workflow files to selected harnesses")
    parser.add_argument("path", nargs="?", default=".", help="project folder (default: current folder)")
    parser.add_argument("--plan", default=PLAN_FILE, help="workflow plan file (use app-workflow-plan.yaml for app plans)")
    parser.add_argument("--force", action="store_true", help="overwrite unmanaged or locally modified target files")
    parser.add_argument("--dry-run", action="store_true", help="show planned sync outputs without changing files")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="remove manifest-tracked outputs, then regenerate from canonical files",
    )
    parser.set_defaults(func=run)


__all__ = [
    "SPEC_KIT_INTEGRATIONS",
    "SYNC_MANIFEST",
    "_component_name",
    "_load_manifest",
    "_markdown_parts",
    "adopt_existing_files",
    "build_outputs",
    "ensure_canonical_layout",
    "load_manifest",
    "manifest_outputs",
    "markdown_parts",
    "register",
    "run",
    "sync_workflow",
    "toml_key",
    "toml_value",
    "yaml_frontmatter",
]
