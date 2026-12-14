"""Non-destructive canonical file reconciliation from workflow-plan diffs."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

import yaml

from ..core.constants import (
    CANONICAL_AGENTS,
    CANONICAL_COMMANDS,
    CANONICAL_GATES,
    CANONICAL_SCRIPTS,
    CANONICAL_SKILLS,
)
from ..core.errors import WorkflowError
from ..core.process import run_agent
from ..plan.exclusions import component_sop_steps, components, workflow_generator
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
from .scripts import scaffold_scripts_and_gates, script_entrypoint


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
    if status in {"customized", "manual"} and not force:
        output_fn(f"  [warning] preserved {status} file {rel_path} (pass --force to delete)")
        return
    if dry_run:
        output_fn(f"  [would prune] {rel_path}")
        return
    file_path.unlink()
    (manifest.get("files") or {}).pop(rel_path, None)
    output_fn(f"  [pruned] {rel_path}")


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
    """Incrementally reconcile canonical files from old_plan -> new_plan without touching unaffected files."""
    generator = workflow_generator(new_plan)
    model = new_plan.get("model")
    manifest = load_canonical_manifest(target)
    all_scripts = new_plan.get("scripts") or []
    all_gates = new_plan.get("gates") or []

    # 1. Scripts
    old_scripts = {str(s["name"]): s for s in (old_plan.get("scripts") or [])}
    new_scripts = {str(s["name"]): s for s in all_scripts}
    for name, script in new_scripts.items():
        runtime = script.get("runtime", "python")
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
            status = check_canonical_status(target, manifest, entry_rel)
            if status in {"customized", "manual"} and not force:
                output_fn(f"  [warning] preserved {status} script {entry_rel} (pass --force to update)")
            elif dry_run:
                output_fn(f"  [would patch] {entry_rel}")
            elif (target / entry_rel).is_file():
                _patch_canonical_file(
                    target, generator=generator, model=model, rel_path=entry_rel,
                    old_item=old_scripts[name], new_item=script, manifest=manifest,
                    sop_steps=component_sop_steps(script), output_fn=output_fn,
                )
    for name, old_script in old_scripts.items():
        if name not in new_scripts:
            entry_rel = (CANONICAL_SCRIPTS / name / script_entrypoint(old_script.get("runtime", "python"))).as_posix()
            _prune_file(target, entry_rel, manifest, force=force, prune=prune, dry_run=dry_run, output_fn=output_fn)

    # 2. Gates
    old_gates = {str(g["name"]): g for g in (old_plan.get("gates") or [])}
    new_gates = {str(g["name"]): g for g in all_gates}
    for name, gate in new_gates.items():
        gate_rel = (CANONICAL_GATES / f"{name}.yaml").as_posix()
        if name not in old_gates:
            scaffold_scripts_and_gates({"scripts": [], "gates": [gate]}, target, dry_run, manifest)
        elif old_gates[name] != gate:
            status = check_canonical_status(target, manifest, gate_rel)
            if status in {"customized", "manual"} and not force:
                output_fn(f"  [warning] preserved {status} gate {gate_rel} (pass --force to update)")
            elif dry_run:
                output_fn(f"  [would update] {gate_rel}")
            else:
                (target / gate_rel).write_text(yaml.safe_dump(gate, sort_keys=False), encoding="utf-8")
                record_canonical_file(manifest, gate_rel, (target / gate_rel).read_bytes(), sop_steps=component_sop_steps(gate))
                output_fn(f"  [gate] updated {gate_rel}")
    for name in old_gates:
        if name not in new_gates:
            _prune_file(target, (CANONICAL_GATES / f"{name}.yaml").as_posix(), manifest, force=force, prune=prune, dry_run=dry_run, output_fn=output_fn)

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
                kind, item, generator, item.get("model") if kind == "agent" else None, scripts=all_scripts, gates=item_gates
            )
            if dry_run:
                output_fn(f"  [would create] {rel_path}")
                continue
            output_fn(f"  [create] {rel_path} ...")
            code, stdout, stderr = run_agent(generator, prompt, target, write=True, timeout=ENHANCE_TIMEOUT, model=model)
            if code != 0 or not (target / rel_path).is_file():
                raise WorkflowError(f"failed to generate {kind}/{name}: {(stderr or stdout)[-400:]}")
            record_canonical_file(manifest, rel_path, (target / rel_path).read_bytes(), sop_steps=component_sop_steps(item))
        elif old_comp[(kind, name)] != item:
            status = check_canonical_status(target, manifest, rel_path)
            if status in {"customized", "manual"} and not force:
                output_fn(f"  [warning] preserved {status} file {rel_path} (pass --force to update)")
            elif dry_run:
                output_fn(f"  [would patch] {rel_path}")
            else:
                _patch_canonical_file(
                    target, generator=generator, model=model, rel_path=rel_path,
                    old_item=old_comp[(kind, name)], new_item=item, manifest=manifest,
                    sop_steps=component_sop_steps(item), output_fn=output_fn,
                )
    for kind, name in old_comp:
        if (kind, name) not in new_comp:
            _prune_file(target, canonical_component_relpath(kind, name), manifest, force=force, prune=prune, dry_run=dry_run, output_fn=output_fn)

    if not dry_run and manifest.get("files"):
        save_canonical_manifest(target, manifest)
