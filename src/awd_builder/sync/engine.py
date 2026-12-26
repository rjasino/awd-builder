"""Canonical layout migration and workflow sync execution."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
from pathlib import Path
from typing import Any

from ..core.constants import (
    CANONICAL_AGENTS,
    CANONICAL_COMMANDS,
    CANONICAL_ROOT,
    CANONICAL_SKILLS,
    EXTERNAL_SKILLS_MANIFEST,
    LEGACY_CANONICAL_AGENTS,
    LEGACY_CANONICAL_COMMANDS,
    LEGACY_CANONICAL_SKILLS,
    TOOLS,
)
from ..core.errors import WorkflowError
from ..core.harnesses import HARNESS_SPECS
from ..core.process import find_executable, run_checked
from ..core.report import get_reporter
from ..plan.exclusions import (
    is_route_excluded,
    workflow_explicit_sync_exclusions,
    workflow_external_skills,
    workflow_generator,
    workflow_harnesses,
)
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


def _load_external_skills_manifest(manifest_path: Path) -> dict[str, list[str]]:
    """Load tool-owned external skill directory paths from the ownership manifest."""
    if not manifest_path.is_file():
        return {}
    try:
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return {}
    if not isinstance(payload, dict) or payload.get("version") != 1:
        return {}
    skills = payload.get("skills")
    if not isinstance(skills, dict):
        return {}
    cleaned: dict[str, list[str]] = {}
    for name, paths in skills.items():
        if isinstance(name, str) and isinstance(paths, list):
            valid_paths = sorted({p for p in paths if isinstance(p, str) and p.strip()})
            if valid_paths:
                cleaned[name] = valid_paths
    return cleaned


def _save_external_skills_manifest(manifest_path: Path, skills: dict[str, list[str]]) -> None:
    """Persist tool-owned external skill directory paths atomically."""
    normalized = {name: sorted(set(paths)) for name, paths in sorted(skills.items()) if paths}
    if not normalized and not manifest_path.exists():
        return
    manifest_text = json.dumps({"version": 1, "skills": normalized}, indent=2) + "\n"
    temporary_path = None
    try:
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        if not manifest_path.exists() or manifest_path.read_text(encoding="utf-8") != manifest_text:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=manifest_path.parent,
                prefix=f".{manifest_path.name}.",
                suffix=".tmp",
                delete=False,
            ) as temporary_file:
                temporary_path = Path(temporary_file.name)
                temporary_file.write(manifest_text)
            os.replace(temporary_path, manifest_path)
    except (OSError, UnicodeError) as error:
        raise WorkflowError(f"could not write external skills manifest {manifest_path}: {error}") from error
    finally:
        if temporary_path is not None:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError:
                pass


def _resolve_external_skills_dirs(
    harnesses: list[str] | tuple[str, ...],
    generator: str,
) -> list[str]:
    """Return deduplicated POSIX relative skill directories for all harnesses and the generator."""
    dirs: list[str] = []
    for harness in harnesses:
        spec = HARNESS_SPECS.get(harness)
        if spec is not None and spec.skills_dir not in dirs:
            dirs.append(spec.skills_dir)
    if generator in TOOLS:
        gen_dir = TOOLS[generator]["skills_dir"]
        if gen_dir not in dirs:
            dirs.append(gen_dir)
    return dirs


def _locate_staged_skill(staging_root: Path, skill: str, preferred_dir: str) -> Path | None:
    """Locate an external skill directory produced by `npx skills add` inside staging_root."""
    candidates = [
        staging_root / preferred_dir / skill,
        staging_root / ".agents/skills" / skill,
        staging_root / ".claude/skills" / skill,
        staging_root / ".opencode/skills" / skill,
        staging_root / ".cursor/skills" / skill,
    ]
    for candidate in candidates:
        if candidate.is_dir():
            return candidate
    for match in sorted(staging_root.rglob(skill)):
        if match.is_dir():
            return match
    return None


def _validate_staged_skill(staging_root: Path, staged_skill: Path) -> None:
    """Reject staged skill symlinks so copies cannot read outside the staging tree."""
    try:
        relative = staged_skill.relative_to(staging_root)
    except ValueError as error:
        raise WorkflowError(f"staged skill escapes temporary directory: {staged_skill}") from error

    current = staging_root
    if current.is_symlink():
        raise WorkflowError(f"staged skill path contains a symlink: {current}")
    for part in relative.parts:
        current /= part
        if current.is_symlink():
            raise WorkflowError(f"staged skill path contains a symlink: {current}")

    for root, dirs, files in os.walk(staged_skill, followlinks=False):
        for name in (*dirs, *files):
            entry = Path(root) / name
            if entry.is_symlink():
                raise WorkflowError(f"staged skill contains a symlink: {entry}")


def ensure_external_skills(
    target: Path | str,
    plan: dict[str, Any],
    *,
    harnesses: list[str] | tuple[str, ...] | None = None,
    dry_run: bool = False,
    strict: bool = False,
) -> list[str]:
    """Install missing external skills across all configured harnesses and uninstall removed ones."""
    target = Path(target).resolve()
    reporter = get_reporter()
    explicit_sync_exclusions = workflow_explicit_sync_exclusions(plan)
    external_skills = [
        (repo, skill)
        for repo, skill in workflow_external_skills(plan)
        if not is_route_excluded(f"skill/{skill}", explicit_sync_exclusions)
    ]
    generator = workflow_generator(plan)
    resolved_harnesses = list(harnesses) if harnesses is not None else workflow_harnesses(plan)
    target_dirs = _resolve_external_skills_dirs(resolved_harnesses, generator)
    skills_agent = TOOLS[generator]["skills_agent"]
    preferred_dir = TOOLS[generator]["skills_dir"]

    manifest_path = target / EXTERNAL_SKILLS_MANIFEST
    _validate_sync_destination(target, manifest_path)
    previous_manifest = _load_external_skills_manifest(manifest_path)

    desired_paths: dict[str, set[str]] = {
        skill: {f"{skills_dir}/{skill}" for skills_dir in target_dirs}
        for _, skill in external_skills
    }

    updated_manifest: dict[str, list[str]] = {}
    for skill_name, tracked_paths in previous_manifest.items():
        desired_for_skill = desired_paths.get(skill_name, set())
        kept_for_skill: list[str] = []
        for rel_path in tracked_paths:
            destination = target / rel_path
            _validate_sync_destination(target, destination)
            if rel_path in desired_for_skill:
                kept_for_skill.append(rel_path)
                continue
            if dry_run:
                reporter.info(f"  would remove {rel_path}")
            else:
                if destination.is_dir():
                    shutil.rmtree(destination)
                elif destination.exists() or destination.is_symlink():
                    destination.unlink()
                reporter.info(f"  removed {rel_path}")
        if kept_for_skill:
            updated_manifest[skill_name] = kept_for_skill

    installed: list[str] = []
    npx: str | None = "npx" if dry_run else None
    npx_error: WorkflowError | None = None

    for repo, skill in external_skills:
        missing_dirs: list[str] = []
        for skills_dir in target_dirs:
            skill_dst = target / skills_dir / skill
            _validate_sync_destination(target, skill_dst)
            if not skill_dst.exists():
                missing_dirs.append(skills_dir)

        if not missing_dirs:
            reporter.info(f"  {'would keep' if dry_run else 'kept'} existing {skill}")
            continue

        args_template = [
            npx or "npx",
            "--yes",
            "skills",
            "add",
            repo,
            "--skill",
            skill,
            "-a",
            skills_agent,
            "--copy",
            "-y",
        ]
        if dry_run:
            reporter.info(f"  would run: {' '.join(args_template)} -> {', '.join(missing_dirs)}")
            installed.append(skill)
            continue

        if npx_error is not None:
            if strict:
                raise npx_error
            reporter.warn(f"skipped external skill '{skill}': {npx_error}")
            continue

        if npx is None:
            try:
                npx = find_executable("npx")
            except WorkflowError as error:
                npx_error = error
                if strict:
                    raise
                reporter.warn(f"could not install external skill '{skill}': {error}")
                continue

        args = [npx, *args_template[1:]]
        try:
            with tempfile.TemporaryDirectory(prefix="awd-builder-ext-skill-") as staging:
                staging_root = Path(staging)
                run_checked(args, staging_root)
                staged_skill = _locate_staged_skill(staging_root, skill, preferred_dir)
                if staged_skill is None:
                    raise WorkflowError(f"installer did not produce skill directory for '{skill}'")
                _validate_staged_skill(staging_root, staged_skill)
                tracked = list(updated_manifest.get(skill, []))
                for skills_dir in missing_dirs:
                    rel_path = f"{skills_dir}/{skill}"
                    skill_dst = target / rel_path
                    _validate_sync_destination(target, skill_dst)
                    skill_dst.parent.mkdir(parents=True, exist_ok=True)
                    if rel_path not in tracked:
                        tracked.append(rel_path)
                    updated_manifest[skill] = tracked
                    shutil.copytree(staged_skill, skill_dst)
            reporter.info(f"  ok {skill} ({', '.join(missing_dirs)})")
            installed.append(skill)
        except (WorkflowError, OSError) as error:
            if strict:
                _save_external_skills_manifest(manifest_path, updated_manifest)
                if isinstance(error, WorkflowError):
                    raise
                raise WorkflowError(f"could not install external skill '{skill}': {error}") from error
            reporter.warn(f"could not install external skill '{skill}': {error}")

    if not dry_run:
        _save_external_skills_manifest(manifest_path, updated_manifest)

    return installed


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
