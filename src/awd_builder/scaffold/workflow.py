"""Core workflow scaffolding logic."""

import hashlib
import os
from pathlib import Path

from ..core.constants import (
    CANONICAL_AGENTS,
    CANONICAL_COMMANDS,
    CANONICAL_SKILLS,
    CUSTOM_BUILDER_SKILLS,
    ENHANCE_SKILL_NAME,
    MEMORY_DIR,
    MEMORY_SKILL_NAME,
    ONBOARDING_SKILL_NAME,
    RESOURCES_DIR,
    TOOLS,
    TRACE_SKILL_DIR,
    TRACE_SKILL_NAME,
    resolved_scripts,
)
from ..core.errors import WorkflowError
from ..core.harnesses import resolve_active_agents_harness
from ..core.process import run_agent
from ..core.report import get_reporter
from ..plan.exclusions import (
    component_sop_steps,
    components,
    is_route_excluded,
    workflow_explicit_sync_exclusions,
    workflow_external_skills,
    workflow_generator,
    workflow_harnesses,
    workflow_sop,
    workflow_sync_exclusions,
)
from ..plan.loader import load_blueprint, resolve_blueprint_file
from ..plan.model import resolve_generator_model
from ..sync.engine import ensure_external_skills, sync_workflow
from ..sync.gates import matching_gates
from .enhance import install_enhance_files
from .manifest import (
    check_canonical_status,
    load_canonical_manifest,
    record_canonical_file,
    save_canonical_manifest,
)
from .memory import copy_missing_files, install_memory_files
from .onboarding import install_onboarding_files
from .prompts import build_prompt, build_script_prompt, print_step
from .scripts import scaffold_scripts_and_gates, unreferenced_script_warnings

AGENT_TIMEOUT = 900
_SNAPSHOT_IGNORED_DIRS = {".git", "__pycache__", "node_modules", ".venv"}


def _file_digest(path: Path) -> bytes:
    """Return the SHA-256 digest of a file."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.digest()


def _snapshot_tree(root: Path) -> dict[str, bytes]:
    """Snapshot relative POSIX paths to file digests under root."""
    snapshot: dict[str, bytes] = {}
    for dirpath, dirnames, filenames in os.walk(root):
        current = Path(dirpath)
        dirnames[:] = sorted(d for d in dirnames if d not in _SNAPSHOT_IGNORED_DIRS)
        for dirname in dirnames:
            dir_path = current / dirname
            if dir_path.is_symlink():
                rel = dir_path.relative_to(root).as_posix()
                snapshot[rel] = b"symlink\0" + os.fsencode(os.readlink(dir_path))
        dirnames[:] = [d for d in dirnames if not (current / d).is_symlink()]
        for filename in sorted(filenames):
            file_path = current / filename
            rel = file_path.relative_to(root).as_posix()
            if file_path.is_symlink():
                snapshot[rel] = b"symlink\0" + os.fsencode(os.readlink(file_path))
            else:
                snapshot[rel] = _file_digest(file_path)
    return snapshot


def _has_symlink_path(root: Path, relative: str) -> bool:
    """Return whether a path or any of its parents under root is a symlink."""
    current = root
    if current.is_symlink():
        return True
    for part in Path(relative).parts:
        current /= part
        if current.is_symlink():
            return True
    return False


def _unexpected_tree_changes(
    before: dict[str, bytes], after: dict[str, bytes], expected_rel: str
) -> list[str]:
    """Return sorted paths outside expected_rel that were added, modified, or deleted."""
    expected = Path(expected_rel).as_posix()
    all_paths = (before.keys() | after.keys()) - {expected}
    return sorted(path for path in all_paths if before.get(path) != after.get(path))


def _run_guarded_agent(generator, prompt, target, expected_rel, model):
    """Run a write-enabled generator agent and fail if files outside expected_rel change."""
    if _has_symlink_path(target, expected_rel):
        raise WorkflowError(f"generator output path '{expected_rel}' contains a symlink")
    before = _snapshot_tree(target)
    code, stdout, stderr = run_agent(
        generator, prompt, target, write=True, timeout=AGENT_TIMEOUT, model=model
    )
    after = _snapshot_tree(target)
    unexpected = _unexpected_tree_changes(before, after, expected_rel)
    if unexpected:
        raise WorkflowError(
            f"generator modified unexpected file(s) outside '{expected_rel}': {', '.join(unexpected)}"
        )
    if _has_symlink_path(target, expected_rel):
        raise WorkflowError(f"generator output path '{expected_rel}' contains a symlink")
    return code, stdout, stderr


def _resolve_sop_for_onboarding(plan, target):
    """Return the SOP mapping from inline plan['sop'] or the referenced blueprint.yaml."""
    sop = workflow_sop(plan)
    if sop is not None:
        return sop
    blueprint_ref = plan.get("blueprint")
    if isinstance(blueprint_ref, str) and blueprint_ref.strip():
        bp_path = resolve_blueprint_file(target, blueprint_ref)
        if bp_path.is_file():
            blueprint = load_blueprint(bp_path)
            return workflow_sop(blueprint)
    return None


def scaffold(plan, target, dry_run):
    """Scaffold canonical workflow directories, skills, components, and sync harnesses."""
    sop = workflow_sop(plan)
    if sop is not None and not dry_run and not sop.get("blueprint_approved", False):
        raise WorkflowError(
            "SOP blueprint must be reviewed and approved (sop.blueprint_approved: true) "
            "before generating backend components"
        )

    generator = workflow_generator(plan)
    tool = TOOLS[generator]
    harnesses = workflow_harnesses(plan)

    reserved = {
        ("skill", MEMORY_SKILL_NAME): "the built-in workflow memory skill",
        ("command", "memory"): "the built-in workflow memory command",
        ("skill", ENHANCE_SKILL_NAME): "the built-in workflow enhance skill",
        ("command", "enhance"): "the built-in workflow enhance command",
        ("skill", ONBOARDING_SKILL_NAME): "the built-in workflow onboarding skill",
        ("command", "onboard"): "the built-in workflow onboarding command",
    }
    for kind, item in components(plan):
        if (kind, item["name"]) in reserved:
            raise WorkflowError(f"{kind} name '{item['name']}' is reserved for {reserved[(kind, item['name'])]}")

    reporter = get_reporter()
    print_step("Folders")

    folders = [
        *(plan.get("folders") or []),
        CANONICAL_AGENTS.as_posix(),
        CANONICAL_COMMANDS.as_posix(),
        CANONICAL_SKILLS.as_posix(),
        tool["agents_dir"],
        tool["commands_dir"],
        tool["skills_dir"],
        MEMORY_DIR,
    ]
    for folder in dict.fromkeys(folders):
        if dry_run:
            reporter.info(f"  would create {folder}")
        else:
            (target / folder).mkdir(parents=True, exist_ok=True)
            reporter.info(f"  ok {folder}")

    explicit_sync_exclusions = workflow_explicit_sync_exclusions(plan)
    external_skills = [
        (repo, skill)
        for repo, skill in workflow_external_skills(plan)
        if not is_route_excluded(f"skill/{skill}", explicit_sync_exclusions)
    ]
    if external_skills:
        print_step(f"External skills ({', '.join(skill for _, skill in external_skills)})")
        ensure_external_skills(target, plan, harnesses=harnesses, dry_run=dry_run, strict=True)

    for skill_name in CUSTOM_BUILDER_SKILLS:
        print_step(f"Local skill: {skill_name}")
        skill_src = RESOURCES_DIR / "skills" / skill_name
        skill_dst = target / CANONICAL_SKILLS / skill_name
        if dry_run:
            reporter.info(f"  would copy missing files from {skill_src} to {skill_dst} (existing files kept)")
        elif copy_missing_files(skill_src, skill_dst):
            reporter.info(f"  installed missing files in {skill_dst.relative_to(target)}")
        else:
            reporter.info(f"  kept existing {skill_dst.relative_to(target)}")

    install_memory_files(target, tool, dry_run)
    install_onboarding_files(target, _resolve_sop_for_onboarding(plan, target), dry_run)
    install_enhance_files(target, dry_run)
    if not dry_run:
        copy_missing_files(TRACE_SKILL_DIR, target / CANONICAL_SKILLS / TRACE_SKILL_NAME)
    canonical_manifest = load_canonical_manifest(target) if not dry_run else None
    created_scripts = scaffold_scripts_and_gates(plan, target, dry_run, canonical_manifest)
    for warning in unreferenced_script_warnings(plan):
        reporter.info(f"  [warning] {warning}")

    print_step("Agents, skills and commands")
    default_model = resolve_generator_model(plan)
    failures = []
    all_scripts = resolved_scripts(plan)
    all_gates = plan.get("gates") or []
    for kind, item in components(plan):
        name = str(item["name"])
        agent_model = item.get("model") if kind == "agent" else None
        item_gates = matching_gates(all_gates, f"{kind}/{name}")
        gated_script_names = {
            str(g["script"]) for g in item_gates if g.get("kind") == "script" and g.get("script")
        }
        item_sop_steps = set(component_sop_steps(item))
        item_instructions = str(item.get("instructions") or "")
        relevant_scripts = [
            s for s in all_scripts
            if str(s["name"]) in gated_script_names
            or str(s["name"]) in item_instructions
            or (item_sop_steps and item_sop_steps.intersection(component_sop_steps(s)))
        ]
        prompt, rel_path = build_prompt(
            kind,
            item,
            agent_model,
            scripts=relevant_scripts,
            gates=item_gates,
        )
        component_path = target / rel_path
        sop_steps = component_sop_steps(item)
        if component_path.exists():
            status = check_canonical_status(target, canonical_manifest, rel_path)
            if status == "customized":
                reporter.info(f"  [{kind}] {name} -> {rel_path} (customized: protected, manual edits preserved)")
            else:
                action = "would keep" if dry_run else "kept"
                reporter.info(f"  [{kind}] {name} -> {rel_path} ({action} existing file)")
            continue
        if dry_run:
            reporter.info(f"  [{kind}] {name} -> {rel_path}")
            reporter.info("  ---- prompt ----")
            reporter.info("\n".join(f"  {line}" for line in prompt.splitlines()))
            reporter.info("  ----------------")
            continue

        reporter.info(f"  [{kind}] {name} -> {rel_path} ...", flush=True)
        code, stdout, stderr = _run_guarded_agent(generator, prompt, target, rel_path, default_model)
        if code == 0 and (target / rel_path).is_file():
            record_canonical_file(
                canonical_manifest,
                rel_path,
                (target / rel_path).read_bytes(),
                origin="generated",
                sop_steps=sop_steps,
            )
            reporter.info("    ok")
        else:
            output = "\n".join(part for part in (stderr.strip(), stdout.strip()) if part)
            reason = output[-300:] or f"exit code {code}, file not written"
            reporter.info(f"    FAILED: {reason}")
            failures.append(f"{kind}/{name}")

    if created_scripts:
        sop_steps_by_id = {
            str(step["id"]): step
            for step in ((sop or {}).get("steps") or [])
            if isinstance(step, dict) and step.get("id")
        }
        for script in created_scripts:
            sname = str(script["name"])
            matched_sop = [
                sop_steps_by_id[sid]
                for sid in component_sop_steps(script)
                if sid in sop_steps_by_id
            ]
            script_prompt, script_rel = build_script_prompt(script, sop_steps=matched_sop)
            if dry_run:
                reporter.info(f"  [script-impl] {sname} -> {script_rel}")
                continue
            reporter.info(f"  [script-impl] {sname} -> {script_rel} ...", flush=True)
            code, stdout, stderr = _run_guarded_agent(
                generator, script_prompt, target, script_rel, default_model
            )
            if code == 0 and (target / script_rel).is_file():
                record_canonical_file(
                    canonical_manifest,
                    script_rel,
                    (target / script_rel).read_bytes(),
                    origin="generated",
                    sop_steps=component_sop_steps(script),
                )
                reporter.info("    ok")
            else:
                output = "\n".join(part for part in (stderr.strip(), stdout.strip()) if part)
                reason = output[-300:] or f"exit code {code}, file not written"
                reporter.info(f"    FAILED: {reason}")
                failures.append(f"script/{sname}")

    if not dry_run and canonical_manifest.get("files"):
        save_canonical_manifest(target, canonical_manifest)

    if failures:
        raise WorkflowError(f"these components failed: {', '.join(failures)}")
    if dry_run:
        reporter.step(f"Sync targets: {', '.join(harnesses)}")
        reporter.info("  would sync canonical files from .awd-builder/canonical to each harness")
    else:
        print_step("Sync harnesses")
        exclusions = workflow_sync_exclusions(plan)
        sync_kwargs = {"active_agents_harness": resolve_active_agents_harness(target, harnesses, plan)}
        if exclusions:
            sync_kwargs["exclusions"] = exclusions
        sync_workflow(target, harnesses, **sync_kwargs)
