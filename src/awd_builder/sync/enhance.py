"""Enhance one canonical workflow file from a Markdown instruction plan."""

import hashlib
from pathlib import Path

from ..core.constants import (
    CANONICAL_AGENTS,
    CANONICAL_COMMANDS,
    CANONICAL_GATES,
    CANONICAL_MANIFEST,
    CANONICAL_SCRIPTS,
    CANONICAL_SKILLS,
    LEGACY_CANONICAL_AGENTS,
    LEGACY_CANONICAL_COMMANDS,
    LEGACY_CANONICAL_SKILLS,
)
from ..core.errors import WorkflowError
from ..core.harnesses import resolve_active_agents_harness
from ..core.process import run_agent
from ..plan.exclusions import (
    workflow_generator,
    workflow_harnesses,
    workflow_sync_exclusions,
)
from ..plan.loader import load_plan
from ..plan.model import resolve_generator_model
from .engine import ensure_canonical_layout, sync_workflow

ENHANCE_TIMEOUT = 900
CANONICAL_ROOTS = (
    CANONICAL_AGENTS,
    CANONICAL_SKILLS,
    CANONICAL_COMMANDS,
    CANONICAL_SCRIPTS,
    CANONICAL_GATES,
)
LEGACY_TO_CANONICAL = (
    (LEGACY_CANONICAL_AGENTS, CANONICAL_AGENTS),
    (LEGACY_CANONICAL_SKILLS, CANONICAL_SKILLS),
    (LEGACY_CANONICAL_COMMANDS, CANONICAL_COMMANDS),
)


def canonical_target(target, requested, *, dry_run=False):
    """Resolve a requested file path to a canonical workflow file and its relative path."""
    requested_path = Path(requested)
    legacy_source_found = False
    if not requested_path.is_absolute():
        for legacy_root, canonical_root in LEGACY_TO_CANONICAL:
            try:
                rel = requested_path.relative_to(legacy_root)
            except ValueError:
                continue
            remapped = canonical_root / rel
            if (target / remapped).is_file():
                print(
                    f"note: '{requested}' was resolved to migrated canonical file '{remapped.as_posix()}'"
                )
                requested_path = remapped
                break
            if dry_run and (target / requested_path).is_file():
                requested_path = remapped
                legacy_source_found = True
                break

    candidate = (target / requested_path).resolve()
    if not candidate.is_file() and not legacy_source_found:
        raise WorkflowError(f"canonical file not found: {candidate}")

    for root in CANONICAL_ROOTS:
        canonical_root = (target / root).resolve()
        try:
            relative = candidate.relative_to(canonical_root)
        except ValueError:
            continue
        return candidate, (root / relative).as_posix()

    roots = ", ".join(root.as_posix() for root in CANONICAL_ROOTS)
    raise WorkflowError(f"target file must be under one of the canonical workflow folders: {roots}")


def build_enhance_prompt(target_relative, instructions_path, instructions):
    """Build the enhancement prompt for a canonical workflow component."""
    return (
        "Improve the selected canonical workflow file according to the enhancement plan below.\n"
        f"Edit exactly this existing file: {target_relative}\n"
        "Do not create, modify, or delete any other file. Preserve the file's canonical format "
        "and any required frontmatter or schema. Make the requested improvements directly in this canonical "
        "source; awd-builder will sync it to the configured harnesses afterward.\n\n"
        f"Enhancement plan ({instructions_path}):\n"
        f"{instructions.rstrip()}\n"
    )


def enhance_component(target, *, file_arg, instructions_arg, workflow_plan_arg, dry_run=False):
    """Enhance a single canonical workflow file from a Markdown plan, then sync harnesses."""
    workflow_plan = load_plan(target / workflow_plan_arg)
    generator = workflow_generator(workflow_plan)
    harnesses = workflow_harnesses(workflow_plan)
    exclusions = workflow_sync_exclusions(workflow_plan)
    ensure_canonical_layout(target, dry_run=dry_run, exclusions=exclusions)
    canonical_file, canonical_relative = canonical_target(target, file_arg, dry_run=dry_run)

    instructions_path = (target / instructions_arg).resolve()
    if not instructions_path.is_file():
        raise WorkflowError(f"enhancement plan not found: {instructions_path}")
    try:
        instructions = instructions_path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as error:
        raise WorkflowError(f"could not read enhancement plan {instructions_path}: {error}") from error
    if not instructions.strip():
        raise WorkflowError(f"enhancement plan is empty: {instructions_path}")

    prompt = build_enhance_prompt(canonical_relative, instructions_arg, instructions)
    model = resolve_generator_model(workflow_plan)
    if dry_run:
        print(f"Would enhance {canonical_relative} with {generator}")
        print(f"  model: {model or '(generator default)'}")
        print(f"  would sync for: {', '.join(harnesses)}")
        print("\n== Prompt")
        print(prompt)
        return

    print(f"Enhancing {canonical_relative} with {generator}...")
    code, stdout, stderr = run_agent(
        generator,
        prompt,
        target,
        write=True,
        timeout=ENHANCE_TIMEOUT,
        model=model,
    )
    if code != 0:
        output = "\n".join(part for part in (stderr.strip(), stdout.strip()) if part)
        reason = output[-800:] or f"exit code {code}"
        raise WorkflowError(f"enhancement failed for {canonical_relative}: {reason}")
    if not canonical_file.is_file():
        raise WorkflowError(f"the generator removed the canonical file: {canonical_relative}")

    print(f"Enhanced {canonical_relative}. Syncing harness outputs...")
    sync_kwargs = {"active_agents_harness": resolve_active_agents_harness(target, harnesses, workflow_plan)}
    if exclusions:
        sync_kwargs["exclusions"] = exclusions
    sync_workflow(target, harnesses, **sync_kwargs)


def enhance_canonical_files(
    target,
    *,
    file_args,
    instructions_label,
    instructions,
    workflow_plan,
    dry_run=False,
    force=False,
    protect_existing=False,
):
    """Enhance one or more canonical workflow files from instructions, then sync harnesses."""
    if not file_args:
        raise WorkflowError("no canonical target files specified for enhancement")
    generator = workflow_generator(workflow_plan)
    harnesses = workflow_harnesses(workflow_plan)
    exclusions = workflow_sync_exclusions(workflow_plan)
    ensure_canonical_layout(target, dry_run=dry_run, exclusions=exclusions)

    resolved = [canonical_target(target, file_arg, dry_run=dry_run) for file_arg in file_args]
    model = resolve_generator_model(workflow_plan)
    manifest = None
    if protect_existing:
        from ..scaffold.manifest import check_canonical_status, load_canonical_manifest

        manifest = load_canonical_manifest(target)
        safe_resolved = []
        for canonical_file, canonical_relative in resolved:
            status = check_canonical_status(target, manifest, canonical_relative)
            if status in {"customized", "manual", "untracked"} and not force:
                print(f"Preserved {status} file {canonical_relative} (pass --force to update)")
            else:
                safe_resolved.append((canonical_file, canonical_relative))
        resolved = safe_resolved
    if not resolved:
        return []
    if dry_run:
        for _, canonical_relative in resolved:
            print(f"Would enhance {canonical_relative} with {generator}")
            print(f"  model: {model or '(generator default)'}")
            print("\n== Prompt")
            print(build_enhance_prompt(canonical_relative, instructions_label, instructions))
        print(f"Would sync for: {', '.join(harnesses)}")
        return []

    snapshots = {canonical_file: canonical_file.read_bytes() for canonical_file, _ in resolved}
    manifest_path = target / CANONICAL_MANIFEST
    manifest_snapshot = manifest_path.read_bytes() if manifest_path.is_file() else None
    updated_relatives = []
    try:
        for canonical_file, canonical_relative in resolved:
            prompt = build_enhance_prompt(canonical_relative, instructions_label, instructions)
            print(f"Enhancing {canonical_relative} with {generator}...")
            code, stdout, stderr = run_agent(
                generator,
                prompt,
                target,
                write=True,
                timeout=ENHANCE_TIMEOUT,
                model=model,
            )
            if code != 0:
                output = "\n".join(part for part in (stderr.strip(), stdout.strip()) if part)
                reason = output[-800:] or f"exit code {code}"
                raise WorkflowError(f"enhancement failed for {canonical_relative}: {reason}")
            if not canonical_file.is_file():
                raise WorkflowError(f"the generator removed the canonical file: {canonical_relative}")
            updated_relatives.append(canonical_relative)

        if manifest is not None:
            changed_manifest = False
            for canonical_file, canonical_relative in resolved:
                record = (manifest.get("files") or {}).get(canonical_relative)
                if isinstance(record, dict):
                    record["sha256"] = hashlib.sha256(canonical_file.read_bytes()).hexdigest()
                    changed_manifest = True
            if changed_manifest:
                from ..scaffold.manifest import save_canonical_manifest

                save_canonical_manifest(target, manifest)
    except Exception:
        for canonical_file, contents in snapshots.items():
            canonical_file.parent.mkdir(parents=True, exist_ok=True)
            canonical_file.write_bytes(contents)
        if manifest_snapshot is None:
            manifest_path.unlink(missing_ok=True)
        else:
            manifest_path.parent.mkdir(parents=True, exist_ok=True)
            manifest_path.write_bytes(manifest_snapshot)
        raise

    print(f"Enhanced {len(updated_relatives)} canonical file(s). Syncing harness outputs...")
    sync_kwargs = {"active_agents_harness": resolve_active_agents_harness(target, harnesses, workflow_plan)}
    if exclusions:
        sync_kwargs["exclusions"] = exclusions
    sync_workflow(target, harnesses, **sync_kwargs)
    return updated_relatives
