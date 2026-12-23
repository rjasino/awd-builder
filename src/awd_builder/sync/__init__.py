"""Canonical workflow component syncing to selected agent harnesses."""

from pathlib import Path

from ..core.constants import PLAN_FILE
from ..core.errors import WorkflowError
from ..core.harnesses import resolve_active_agents_harness
from ..core.report import get_reporter
from ..plan.loader import load_normalized_plan
from .components import Component, load_canonical_components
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
    component_name,
    component_routes,
    markdown_parts,
    toml_key,
    toml_value,
    yaml_frontmatter,
)
from .markdown import markdown_parts as _markdown_parts
from .outputs import SPEC_KIT_INTEGRATIONS, build_outputs


def run(args):
    reporter = get_reporter()
    target = Path(args.path).resolve()
    plan_path = target / args.plan
    normalized = load_normalized_plan(plan_path)
    plan = normalized.raw
    harnesses = list(normalized.harnesses)
    if normalized.kind == "app":
        if not harnesses:
            raise WorkflowError("this app plan uses a custom Spec Kit integration without an awd-builder sync adapter")
        active_agents_harness = resolve_active_agents_harness(target, harnesses)
    else:
        active_agents_harness = resolve_active_agents_harness(target, harnesses, plan)
    exclusions = list(normalized.exclusions)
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
            reporter.info(f"Would reset {len(managed_outputs)} manifest-tracked output path(s):")
            for relative, destination in managed_outputs:
                missing = " (already missing)" if not destination.exists() and not destination.is_symlink() else ""
                reporter.info(f"  {relative}{missing}")
        reporter.info(f"Would sync {len(outputs)} file(s) for: {', '.join(harnesses)}")
        for warning in dict.fromkeys(warnings):
            reporter.info(f"  warning: {warning}")
        return 0
    sync_workflow(
        target,
        harnesses,
        force=args.force,
        reset=args.reset,
        active_agents_harness=active_agents_harness,
        exclusions=exclusions,
    )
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
    "Component",
    "SPEC_KIT_INTEGRATIONS",
    "SYNC_MANIFEST",
    "adopt_existing_files",
    "build_outputs",
    "component_name",
    "component_routes",
    "ensure_canonical_layout",
    "load_canonical_components",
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
