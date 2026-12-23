"""Canonical layout migration and workflow sync execution."""

import json
import shutil
from pathlib import Path

from ..core.constants import (
    CANONICAL_AGENTS,
    CANONICAL_COMMANDS,
    CANONICAL_ROOT,
    CANONICAL_SKILLS,
    LEGACY_CANONICAL_AGENTS,
    LEGACY_CANONICAL_COMMANDS,
    LEGACY_CANONICAL_SKILLS,
)
from ..core.errors import WorkflowError
from ..core.report import get_reporter
from ..plan.exclusions import is_route_excluded
from .manifest import SYNC_MANIFEST, adopt_existing_files, digest, load_manifest, manifest_outputs
from .outputs import INTERNAL_FALLBACK_SKILL_PREFIXES, build_outputs, is_component_excluded


def ensure_canonical_layout(target, *, dry_run=False, exclusions=()):
    """Migrate legacy `.agents/` canonical workflow files to `.awd-builder/canonical/` once."""
    target = Path(target).resolve()
    canonical_root = target / CANONICAL_ROOT
    if canonical_root.exists():
        return False

    legacy_dirs = (
        (LEGACY_CANONICAL_AGENTS, CANONICAL_AGENTS),
        (LEGACY_CANONICAL_COMMANDS, CANONICAL_COMMANDS),
        (LEGACY_CANONICAL_SKILLS, CANONICAL_SKILLS),
    )
    if not any((target / legacy_dir).is_dir() for legacy_dir, _ in legacy_dirs):
        return False

    if dry_run:
        get_reporter().info(f"Would migrate legacy .agents/ canonical files to {CANONICAL_ROOT.as_posix()}")
        return True

    adopted = []
    for legacy_rel, canonical_rel in legacy_dirs:
        src_dir = target / legacy_rel
        dst_dir = target / canonical_rel
        if not src_dir.is_dir():
            continue
        if legacy_rel == LEGACY_CANONICAL_SKILLS:
            for entry in sorted(src_dir.iterdir()):
                if not entry.is_dir():
                    continue
                if entry.name.startswith(INTERNAL_FALLBACK_SKILL_PREFIXES):
                    for file_path in entry.rglob("*"):
                        if file_path.is_file():
                            adopted.append(file_path.relative_to(target).as_posix())
                    continue
                if exclusions and is_route_excluded(f"skill/{entry.name}", exclusions):
                    continue
                dst_skill = dst_dir / entry.name
                dst_skill.mkdir(parents=True, exist_ok=True)
                for file_path in entry.rglob("*"):
                    if file_path.is_file():
                        rel = file_path.relative_to(entry)
                        target_file = dst_skill / rel
                        target_file.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copyfile(file_path, target_file)
                        adopted.append(file_path.relative_to(target).as_posix())
        else:
            kind = "agent" if legacy_rel == LEGACY_CANONICAL_AGENTS else "command"
            dst_dir.mkdir(parents=True, exist_ok=True)
            for file_path in sorted(src_dir.glob("*.md")):
                if file_path.is_file():
                    if exclusions and is_component_excluded(kind, file_path, exclusions):
                        continue
                    shutil.copyfile(file_path, dst_dir / file_path.name)
                    adopted.append(file_path.relative_to(target).as_posix())

    adopt_existing_files(target, adopted)
    get_reporter().info(f"  migrated legacy .agents/ canonical files to {CANONICAL_ROOT.as_posix()}")
    return True


def _validate_sync_destination(target, destination):
    try:
        relative = destination.relative_to(target)
    except ValueError as error:
        raise WorkflowError(f"sync target escapes project directory: {destination}") from error

    current = target
    for part in relative.parts:
        if part in ("", ".", ".."):
            raise WorkflowError(f"invalid sync target path: {destination}")
        current /= part
        if current.is_symlink():
            raise WorkflowError(f"sync target path contains a symlink: {current}")
        try:
            current.resolve().relative_to(target)
        except ValueError as error:
            raise WorkflowError(f"sync target escapes project directory: {destination}") from error


def ensure_plan_folders(target, folders, *, dry_run=False):
    """Create any missing project folders declared in the workflow plan."""
    target = Path(target).resolve()
    created = []
    for folder in dict.fromkeys(folders or ()):
        if not isinstance(folder, str) or not folder.strip():
            continue
        destination = target / folder
        _validate_sync_destination(target, destination)
        if destination.exists():
            if not destination.is_dir():
                raise WorkflowError(f"planned folder path exists and is not a directory: {folder}")
            continue
        if dry_run:
            get_reporter().info(f"Would create folder: {folder}")
        else:
            try:
                destination.mkdir(parents=True, exist_ok=True)
            except OSError as error:
                raise WorkflowError(f"could not create planned folder {destination}: {error}") from error
            get_reporter().info(f"  created folder {folder}")
        created.append(folder)
    return created


def sync_workflow(
    target, harnesses, *, force=False, reset=False, active_agents_harness=None, exclusions=()
):
    """Materialize canonical components, refusing to overwrite unmanaged edits."""
    target = Path(target).resolve()
    ensure_canonical_layout(target, exclusions=exclusions)
    try:
        outputs, warnings = build_outputs(
            target,
            harnesses,
            active_agents_harness=active_agents_harness,
            exclusions=exclusions,
        )
    except OSError as error:
        raise WorkflowError(f"could not read canonical workflow files in {target}: {error}") from error
    manifest_path = target / SYNC_MANIFEST
    _validate_sync_destination(target, manifest_path)
    for relative in outputs:
        _validate_sync_destination(target, target / relative)
    previous = load_manifest(manifest_path)
    managed_outputs = manifest_outputs(target, previous) if reset else []
    for _, destination in managed_outputs:
        _validate_sync_destination(target, destination)
    conflicts = []
    for relative, data in outputs.items():
        destination = target / relative
        if not destination.exists():
            continue
        try:
            current = destination.read_bytes()
        except OSError as error:
            raise WorkflowError(f"could not inspect sync target {destination}: {error}") from error
        if current == data:
            continue
        previous_hash = previous.get(relative.as_posix())
        if reset and relative.as_posix() in previous:
            continue
        if not force and (not previous_hash or digest(current) != previous_hash):
            conflicts.append(relative.as_posix())
    if conflicts:
        raise WorkflowError(
            "sync would overwrite unmanaged or locally modified files: "
            f"{', '.join(conflicts)} (edit the canonical .awd-builder/canonical source, or rerun with --force)"
        )

    if reset:
        for _, destination in managed_outputs:
            if destination.is_file() or destination.is_symlink():
                try:
                    destination.unlink()
                except OSError as error:
                    raise WorkflowError(f"could not remove managed sync output {destination}: {error}") from error
        previous = {}

    updated = dict(previous)
    for relative, data in outputs.items():
        destination = target / relative
        try:
            if destination.exists() and destination.read_bytes() == data:
                updated[relative.as_posix()] = digest(data)
                continue
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(data)
        except OSError as error:
            raise WorkflowError(f"could not write sync target {destination}: {error}") from error
        updated[relative.as_posix()] = digest(data)

    manifest_text = json.dumps({"version": 1, "files": updated}, indent=2) + "\n"
    try:
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        if not manifest_path.exists() or manifest_path.read_text(encoding="utf-8") != manifest_text:
            manifest_path.write_text(manifest_text, encoding="utf-8")
    except OSError as error:
        raise WorkflowError(f"could not write sync manifest {manifest_path}: {error}") from error
    reporter = get_reporter()
    reporter.info(f"  synced {len(outputs)} file(s) for: {', '.join(harnesses)}")
    for warning in dict.fromkeys(warnings):
        reporter.info(f"  warning: {warning}")
