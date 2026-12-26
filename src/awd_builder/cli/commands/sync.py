"""CLI subcommand: awd-builder sync."""

from pathlib import Path

from ...core.errors import WorkflowError
from ...core.harnesses import resolve_active_agents_harness
from ...plan.loader import load_normalized_plan, resolve_plan_file
from ...sync.capabilities import format_capability_report
from ...sync.engine import ensure_canonical_layout, ensure_external_skills, ensure_plan_folders, sync_workflow
from ...sync.manifest import SYNC_MANIFEST, load_manifest, manifest_outputs
from ...sync.outputs import build_outputs


def run(args):
    """Handle `awd-builder sync`."""
    target = Path(args.path).resolve()
    plan_path = resolve_plan_file(target, args.plan)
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
        ensure_plan_folders(target, plan.get("folders") or [], dry_run=True)
        if normalized.kind == "workflow":
            ensure_external_skills(target, plan, harnesses=harnesses, dry_run=True, strict=False)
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
    if normalized.kind == "workflow":
        ensure_external_skills(target, plan, harnesses=harnesses, dry_run=False, strict=False)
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
    """Register the `sync` subcommand."""
    parser = subparsers.add_parser(
        "sync", help="sync canonical .awd-builder/canonical workflow files to selected harnesses"
    )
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
