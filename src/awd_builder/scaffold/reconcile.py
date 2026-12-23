"""Non-destructive canonical file reconciliation from workflow-plan diffs."""

from __future__ import annotations

import shutil
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import yaml

from ..core.constants import (
    CANONICAL_AGENTS,
    CANONICAL_COMMANDS,
    CANONICAL_GATES,
    CANONICAL_MANIFEST,
    CANONICAL_ROOT,
    CANONICAL_SCRIPTS,
    CANONICAL_SKILLS,
    resolved_scripts,
)
from ..core.errors import WorkflowError
from ..core.process import run_agent
from ..plan.exclusions import component_sop_steps, components, workflow_generator
from ..plan.model import resolve_generator_model
from ..sync.enhance import ENHANCE_TIMEOUT
from ..sync.gates import matching_gates
from .enhance_prompts import build_canonical_patch_prompt
from .manifest import (
    check_canonical_status,
    load_canonical_manifest,
    record_canonical_file,
    save_canonical_manifest,
)
from .prompts import build_prompt, build_script_prompt
from .scripts import scaffold_scripts_and_gates, script_entrypoint, script_spec_data


def canonical_component_relpath(kind: str, name: str) -> str:
    """Return the canonical relative path for an agent, command, or skill."""
    if kind == "agent":
        return (CANONICAL_AGENTS / f"{name}.md").as_posix()
    if kind == "command":
        return (CANONICAL_COMMANDS / f"{name}.md").as_posix()
    if kind == "skill":
        return (CANONICAL_SKILLS / name / "SKILL.md").as_posix()
    raise WorkflowError(f"unsupported component kind: {kind}")


def _patch_canonical_file(
    target: Path,
    *,
    generator: str,
    model: str | None,
    rel_path: str,
    old_item: dict[str, Any] | None,
    new_item: dict[str, Any],
    manifest: dict[str, Any],
    sop_steps: list[str],
    output_fn: Callable[[str], None],
) -> None:
    file_path = target / rel_path
    current_content = file_path.read_text(encoding="utf-8")
    prompt = build_canonical_patch_prompt(rel_path, current_content, old_item, new_item)
    output_fn(f"  [patch] {rel_path} ...")
    code, stdout, stderr = run_agent(
        generator,
        prompt,
        target,
        write=True,
        timeout=ENHANCE_TIMEOUT,
        model=model,
    )
    if code != 0 or not file_path.is_file():
        detail = "\n".join(part for part in (stderr.strip(), stdout.strip()) if part)[-400:]
        raise WorkflowError(f"failed to patch {rel_path}: {detail or f'exit code {code}'}")
    record_canonical_file(
        manifest,
        rel_path,
        file_path.read_bytes(),
        origin="generated",
        sop_steps=sop_steps,
    )


def _prune_file(
    target: Path,
    rel_path: str,
    manifest: dict[str, Any],
    *,
    force: bool,
    prune: bool,
    dry_run: bool,
    output_fn: Callable[[str], None],
) -> None:
    file_path = target / rel_path
    if not file_path.is_file():
        return
    status = check_canonical_status(target, manifest, rel_path)
    if not prune:
        output_fn(f"  [kept] removed from plan: {rel_path} (pass --prune to delete)")
        return
    if status in {"customized", "manual", "untracked"} and not force:
        output_fn(f"  [warning] preserved {status} file {rel_path} (pass --force to delete)")
        return
    if dry_run:
        output_fn(f"  [would prune] {rel_path}")
        return
    file_path.unlink()
    (manifest.get("files") or {}).pop(rel_path, None)
    output_fn(f"  [pruned] {rel_path}")


def _reconcile_canonical_from_plan(
    target: Path,
    old_plan: dict[str, Any],
    new_plan: dict[str, Any],
    *,
    force: bool = False,
    prune: bool = False,
    dry_run: bool = False,
    output_fn: Callable[[str], None] = print,
) -> None:
    """Incrementally reconcile canonical files from old_plan -> new_plan without touching unaffected files."""
    generator = workflow_generator(new_plan)
    model = resolve_generator_model(new_plan)
    manifest = load_canonical_manifest(target)
    all_scripts = resolved_scripts(new_plan)
    all_gates = new_plan.get("gates") or []

    # 1. Scripts
    old_scripts = {str(s["name"]): s for s in resolved_scripts(old_plan)}
    new_scripts = {str(s["name"]): s for s in all_scripts}
    for name, script in new_scripts.items():
        runtime = script["runtime"]
        entry_rel = (CANONICAL_SCRIPTS / name / script_entrypoint(runtime)).as_posix()
        if name not in old_scripts:
            created = scaffold_scripts_and_gates({"scripts": [script], "gates": []}, target, dry_run, manifest)
            if created and not dry_run:
                script_prompt, script_rel = build_script_prompt(script)
                code, stdout, stderr = run_agent(
                    generator, script_prompt, target, write=True, timeout=ENHANCE_TIMEOUT, model=model
                )
                if code != 0 or not (target / script_rel).is_file():
                    raise WorkflowError(f"failed to generate script '{name}': {(stderr or stdout)[-400:]}")
                record_canonical_file(
                    manifest, script_rel, (target / script_rel).read_bytes(), sop_steps=component_sop_steps(script)
                )
        elif old_scripts[name] != script:
            old_entry_rel = (CANONICAL_SCRIPTS / name / script_entrypoint(old_scripts[name]["runtime"])).as_posix()
            spec_rel = (CANONICAL_SCRIPTS / name / "spec.yaml").as_posix()
            tracked_paths = (spec_rel, old_entry_rel, entry_rel)
            protected = []
            if not force:
                for rel_path in dict.fromkeys(tracked_paths):
                    status = check_canonical_status(target, manifest, rel_path)
                    if status in {"customized", "manual", "untracked"}:
                        protected.append(f"{status} {rel_path}")
            if protected:
                output_fn(f"  [warning] preserved {', '.join(protected)} (pass --force to update)")
                continue
            if dry_run:
                output_fn(f"  [would update] {spec_rel}")
                if old_entry_rel != entry_rel:
                    output_fn(f"  [would migrate] {old_entry_rel} -> {entry_rel}")
                output_fn(f"  [would patch] {entry_rel}")
                continue

            old_entry_path = target / old_entry_rel
            entry_path = target / entry_rel
            if old_entry_rel != entry_rel and old_entry_path.is_file() and not entry_path.exists():
                entry_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(old_entry_path), str(entry_path))
                (manifest.get("files") or {}).pop(old_entry_rel, None)
            if not entry_path.is_file():
                scaffold_scripts_and_gates({"scripts": [script], "gates": []}, target, False, manifest)
            _patch_canonical_file(
                target,
                generator=generator,
                model=model,
                rel_path=entry_rel,
                old_item=old_scripts[name],
                new_item=script,
                manifest=manifest,
                sop_steps=component_sop_steps(script),
                output_fn=output_fn,
            )
            spec_path = target / spec_rel
            spec_path.parent.mkdir(parents=True, exist_ok=True)
            spec_path.write_text(yaml.safe_dump(script_spec_data(script), sort_keys=False), encoding="utf-8")
            record_canonical_file(manifest, spec_rel, spec_path.read_bytes(), sop_steps=component_sop_steps(script))
            if old_entry_rel != entry_rel and old_entry_path.is_file():
                old_entry_path.unlink()
                (manifest.get("files") or {}).pop(old_entry_rel, None)
    for name, old_script in old_scripts.items():
        if name not in new_scripts:
            script_dir = CANONICAL_SCRIPTS / name
            for rel_path in (
                (script_dir / script_entrypoint(old_script["runtime"])).as_posix(),
                (script_dir / "spec.yaml").as_posix(),
            ):
                _prune_file(target, rel_path, manifest, force=force, prune=prune, dry_run=dry_run, output_fn=output_fn)

    # 2. Gates
    old_gates = {str(g["name"]): g for g in (old_plan.get("gates") or [])}
    new_gates = {str(g["name"]): g for g in all_gates}
    for name, gate in new_gates.items():
        gate_rel = (CANONICAL_GATES / f"{name}.yaml").as_posix()
        if name not in old_gates:
            scaffold_scripts_and_gates({"scripts": [], "gates": [gate]}, target, dry_run, manifest)
        elif old_gates[name] != gate:
            status = check_canonical_status(target, manifest, gate_rel)
            if status in {"customized", "manual", "untracked"} and not force:
                output_fn(f"  [warning] preserved {status} gate {gate_rel} (pass --force to update)")
            elif dry_run:
                output_fn(f"  [would update] {gate_rel}")
            else:
                (target / gate_rel).write_text(yaml.safe_dump(gate, sort_keys=False), encoding="utf-8")
                record_canonical_file(
                    manifest, gate_rel, (target / gate_rel).read_bytes(), sop_steps=component_sop_steps(gate)
                )
                output_fn(f"  [gate] updated {gate_rel}")
    for name in old_gates:
        if name not in new_gates:
            _prune_file(
                target,
                (CANONICAL_GATES / f"{name}.yaml").as_posix(),
                manifest,
                force=force,
                prune=prune,
                dry_run=dry_run,
                output_fn=output_fn,
            )

    # 3. Agents, skills, commands
    old_comp = {(kind, str(item["name"])): item for kind, item in components(old_plan)}
    new_comp = {(kind, str(item["name"])): item for kind, item in components(new_plan)}
    for (kind, name), item in new_comp.items():
        rel_path = canonical_component_relpath(kind, name)
        if (kind, name) not in old_comp and (target / rel_path).is_file() and not force:
            output_fn(f"  [warning] preserved existing file {rel_path} (pass --force to replace)")
            continue
        if (kind, name) not in old_comp or not (target / rel_path).is_file():
            item_gates = matching_gates(all_gates, f"{kind}/{name}")
            prompt, _ = build_prompt(
                kind, item, item.get("model") if kind == "agent" else None, scripts=all_scripts, gates=item_gates
            )
            if dry_run:
                output_fn(f"  [would create] {rel_path}")
                continue
            output_fn(f"  [create] {rel_path} ...")
            code, stdout, stderr = run_agent(
                generator, prompt, target, write=True, timeout=ENHANCE_TIMEOUT, model=model
            )
            if code != 0 or not (target / rel_path).is_file():
                raise WorkflowError(f"failed to generate {kind}/{name}: {(stderr or stdout)[-400:]}")
            record_canonical_file(
                manifest, rel_path, (target / rel_path).read_bytes(), sop_steps=component_sop_steps(item)
            )
        elif old_comp[(kind, name)] != item:
            status = check_canonical_status(target, manifest, rel_path)
            if status in {"customized", "manual", "untracked"} and not force:
                output_fn(f"  [warning] preserved {status} file {rel_path} (pass --force to update)")
            elif dry_run:
                output_fn(f"  [would patch] {rel_path}")
            else:
                _patch_canonical_file(
                    target,
                    generator=generator,
                    model=model,
                    rel_path=rel_path,
                    old_item=old_comp[(kind, name)],
                    new_item=item,
                    manifest=manifest,
                    sop_steps=component_sop_steps(item),
                    output_fn=output_fn,
                )
    for kind, name in old_comp:
        if (kind, name) not in new_comp:
            _prune_file(
                target,
                canonical_component_relpath(kind, name),
                manifest,
                force=force,
                prune=prune,
                dry_run=dry_run,
                output_fn=output_fn,
            )

    if not dry_run and (manifest.get("files") or (target / CANONICAL_MANIFEST).exists()):
        save_canonical_manifest(target, manifest)


def reconcile_canonical_from_plan(
    target: Path,
    old_plan: dict[str, Any],
    new_plan: dict[str, Any],
    *,
    force: bool = False,
    prune: bool = False,
    dry_run: bool = False,
    output_fn: Callable[[str], None] = print,
) -> None:
    """Reconcile canonical files transactionally, restoring them if generation fails."""
    target = Path(target)
    canonical_root = target / CANONICAL_ROOT
    manifest_path = target / CANONICAL_MANIFEST
    had_canonical_root = canonical_root.exists()
    had_manifest = manifest_path.exists()

    with tempfile.TemporaryDirectory() as temp_dir:
        backup_root = Path(temp_dir) / "canonical"
        backup_manifest = Path(temp_dir) / "manifest.json"
        if had_canonical_root:
            shutil.copytree(canonical_root, backup_root, symlinks=True)
        if had_manifest:
            shutil.copy2(manifest_path, backup_manifest)
        try:
            _reconcile_canonical_from_plan(
                target,
                old_plan,
                new_plan,
                force=force,
                prune=prune,
                dry_run=dry_run,
                output_fn=output_fn,
            )
        except Exception:
            if canonical_root.exists():
                shutil.rmtree(canonical_root)
            if had_canonical_root:
                shutil.copytree(backup_root, canonical_root, symlinks=True)
            if manifest_path.exists():
                manifest_path.unlink()
            if had_manifest:
                manifest_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(backup_manifest, manifest_path)
            raise
