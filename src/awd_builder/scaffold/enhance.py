"""Unified, non-destructive multi-layer workflow enhancement orchestrator."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any, Callable

import yaml

from ..core.constants import (
    CANONICAL_COMMANDS,
    CANONICAL_ROOT,
    CANONICAL_SKILLS,
    ENHANCE_COMMAND_FILE,
    ENHANCE_SKILL_DIR,
    ENHANCE_SKILL_NAME,
    PLAN_FILE,
)
from ..core.errors import WorkflowError
from ..core.harnesses import resolve_active_agents_harness
from ..core.process import run_agent
from ..plan.exclusions import (
    workflow_generator,
    workflow_harnesses,
    workflow_sync_exclusions,
)
from ..plan.loader import load_blueprint, load_plan, resolve_blueprint_file, resolve_plan_file
from ..plan.model import resolve_generator_model
from ..plan.validation import validate_blueprint, validate_plan
from ..sync.engine import ensure_canonical_layout, sync_workflow
from ..sync.enhance import enhance_canonical_files, enhance_component
from .blueprint_init import synthesize_workflow_plan
from .enhance_prompts import (
    build_blueprint_enhance_prompt,
    build_enhance_classify_prompt,
    build_plan_enhance_prompt,
    build_workflow_plan_incremental_prompt,
)
from .interview import INTERVIEW_TIMEOUT_SECONDS, extract_yaml_text
from .manifest import unified_diff_text
from .memory import copy_missing_files
from .prompts import print_step
from .reconcile import reconcile_canonical_from_plan
from .sop_ingest import ingest_sop_files

VALID_SCOPES = ("auto", "process", "plan", "component")


def install_enhance_files(target: Path, dry_run: bool) -> None:
    """Install canonical workflow-enhance skill and /enhance command if missing."""
    print_step("Workflow enhance")
    canonical_skill_dst = target / CANONICAL_SKILLS / ENHANCE_SKILL_NAME
    canonical_command_dst = target / CANONICAL_COMMANDS / "enhance.md"

    if dry_run:
        print(f"  would install canonical enhance skill -> {canonical_skill_dst}")
        print(f"  would install canonical /enhance command -> {canonical_command_dst}")
        return

    if copy_missing_files(ENHANCE_SKILL_DIR, canonical_skill_dst):
        print(f"  installed canonical skill in {canonical_skill_dst.relative_to(target)}")
    else:
        print(f"  kept existing {canonical_skill_dst.relative_to(target)}")

    canonical_command_dst.parent.mkdir(parents=True, exist_ok=True)
    if not canonical_command_dst.exists():
        shutil.copyfile(ENHANCE_COMMAND_FILE, canonical_command_dst)
        print(f"  installed {canonical_command_dst.relative_to(target)}")
    else:
        print(f"  kept existing {canonical_command_dst.relative_to(target)}")


def _confirm(prompt: str, *, approve: bool, input_fn: Callable[[str], str]) -> bool:
    if approve:
        return True
    answer = input_fn(f"{prompt} [y/N]: ").strip().lower()
    return answer in {"y", "yes"}


def _resolve_request_text(
    target: Path,
    *,
    instructions_arg: str | None,
    request_arg: str | None,
) -> tuple[str, str]:
    if instructions_arg and request_arg:
        raise WorkflowError("specify either --instructions or --request, not both")
    if instructions_arg:
        instructions_path = (target / instructions_arg).resolve()
        if not instructions_path.is_file():
            raise WorkflowError(f"enhancement plan not found: {instructions_path}")
        try:
            text = instructions_path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as error:
            raise WorkflowError(f"could not read enhancement plan {instructions_path}: {error}") from error
        if not text.strip():
            raise WorkflowError(f"enhancement plan is empty: {instructions_path}")
        return instructions_arg, text
    if request_arg and request_arg.strip():
        return "inline --request", request_arg.strip()
    raise WorkflowError("provide either --instructions <plan.md> or --request <description>")


def _list_canonical_paths(target: Path) -> list[str]:
    root = target / CANONICAL_ROOT
    if not root.is_dir():
        return []
    return sorted(
        path.relative_to(target).as_posix()
        for path in root.rglob("*")
        if path.is_file()
    )


def _plan_summary(plan: dict[str, Any]) -> str:
    lines = [f"name: {plan.get('name')}"]
    for key in ("agents", "skills", "commands", "scripts", "gates"):
        items = [str(item.get("name")) for item in (plan.get(key) or []) if isinstance(item, dict) and item.get("name")]
        lines.append(f"{key}: {', '.join(items) if items else '(none)'}")
    return "\n".join(lines)


def classify_enhancement_scope(
    target: Path,
    request_text: str,
    *,
    plan: dict[str, Any],
    has_blueprint: bool,
    generator: str,
) -> tuple[str, str, list[str]]:
    """Classify an enhancement request into (scope, rationale, target_files)."""
    prompt = build_enhance_classify_prompt(
        request_text,
        has_blueprint=has_blueprint,
        plan_summary=_plan_summary(plan),
        canonical_paths=_list_canonical_paths(target),
    )
    code, stdout, stderr = run_agent(
        generator,
        prompt,
        target,
        write=False,
        timeout=INTERVIEW_TIMEOUT_SECONDS,
        model=resolve_generator_model(plan),
    )
    if code != 0:
        detail = (stderr or stdout).strip()[-800:]
        raise WorkflowError(f"enhancement classification failed ({code}): {detail}")
    try:
        parsed = yaml.safe_load(extract_yaml_text(stdout))
    except yaml.YAMLError as error:
        raise WorkflowError(f"classifier returned invalid YAML: {error}") from error
    if not isinstance(parsed, dict):
        raise WorkflowError("classifier output must be a YAML mapping")

    scope = str(parsed.get("scope") or "").strip().lower()
    if scope not in {"process", "plan", "component"}:
        raise WorkflowError(f"classifier returned unsupported scope: {scope!r}")
    if scope == "process" and not has_blueprint:
        scope = "plan"
    rationale = str(parsed.get("rationale") or "").strip()
    targets = [str(item) for item in (parsed.get("target_files") or []) if item]
    return scope, rationale, targets


def _run_yaml_generator(
    target: Path,
    *,
    generator: str,
    model: str | None,
    prompt: str,
    label: str,
) -> dict[str, Any]:
    code, stdout, stderr = run_agent(
        generator,
        prompt,
        target,
        write=False,
        timeout=INTERVIEW_TIMEOUT_SECONDS,
        model=model,
    )
    if code != 0:
        detail = (stderr or stdout).strip()[-800:]
        raise WorkflowError(f"{label} failed ({code}): {detail}")
    try:
        parsed = yaml.safe_load(extract_yaml_text(stdout))
    except yaml.YAMLError as error:
        raise WorkflowError(f"{label} returned invalid YAML: {error}") from error
    if not isinstance(parsed, dict):
        raise WorkflowError(f"{label} output must be a YAML mapping")
    return parsed


def _sync_after_enhance(target: Path, workflow_plan: dict[str, Any], output_fn: Callable[[str], None]) -> None:
    harnesses = workflow_harnesses(workflow_plan)
    exclusions = workflow_sync_exclusions(workflow_plan)
    output_fn(f"Syncing harness outputs for: {', '.join(harnesses)}")
    sync_kwargs = {"active_agents_harness": resolve_active_agents_harness(target, harnesses, workflow_plan)}
    if exclusions:
        sync_kwargs["exclusions"] = exclusions
    sync_workflow(target, harnesses, **sync_kwargs)


def _restore_text_file(path: Path, contents: str | None) -> None:
    if contents is None:
        path.unlink(missing_ok=True)
    else:
        path.write_text(contents, encoding="utf-8")


def enhance_workflow(
    target: Path | str,
    *,
    file_arg: str | None = None,
    instructions_arg: str | None = None,
    request_arg: str | None = None,
    scope_arg: str = "auto",
    blueprint_arg: str | None = None,
    sop_files: list[str] | None = None,
    workflow_plan_arg: str = PLAN_FILE,
    approve: bool = False,
    force: bool = False,
    prune: bool = False,
    dry_run: bool = False,
    input_fn: Callable[[str], str] = input,
    output_fn: Callable[[str], None] = print,
) -> None:
    """Single entry point to enhance a workflow across process, plan, or component scopes."""
    if scope_arg not in VALID_SCOPES:
        raise WorkflowError(f"unsupported scope {scope_arg!r}; choose from {', '.join(VALID_SCOPES)}")

    root = Path(target).resolve()
    if file_arg:
        if scope_arg not in {"auto", "component"}:
            raise WorkflowError("--file can only be used with --scope auto or --scope component")
        if instructions_arg and request_arg:
            raise WorkflowError("specify either --instructions or --request, not both")
        if not instructions_arg:
            instructions_label, instructions_text = _resolve_request_text(
                root, instructions_arg=None, request_arg=request_arg
            )
            plan = load_plan(resolve_plan_file(root, workflow_plan_arg))
            enhance_canonical_files(
                root,
                file_args=[file_arg],
                instructions_label=instructions_label,
                instructions=instructions_text,
                workflow_plan=plan,
                dry_run=dry_run,
            )
            return
        enhance_component(
            root,
            file_arg=file_arg,
            instructions_arg=instructions_arg,
            workflow_plan_arg=workflow_plan_arg,
            dry_run=dry_run,
        )
        return

    instructions_label, request_text = _resolve_request_text(
        root, instructions_arg=instructions_arg, request_arg=request_arg
    )
    plan_path = resolve_plan_file(root, workflow_plan_arg)
    bp_path = resolve_blueprint_file(root, blueprint_arg)
    has_blueprint = bp_path.is_file()
    missing_plan_for_process = (
        not plan_path.is_file()
        and has_blueprint
        and scope_arg in {"auto", "process"}
        and plan_path.resolve() == (root / PLAN_FILE).resolve()
    )
    if missing_plan_for_process:
        blueprint_settings = load_blueprint(bp_path)
        old_plan: dict[str, Any] = {}
        generator = workflow_generator(blueprint_settings)
        model = blueprint_settings.get("model")
    else:
        old_plan = load_plan(plan_path)
        generator = workflow_generator(old_plan)
        model = resolve_generator_model(old_plan)
    ensure_canonical_layout(root, dry_run=dry_run, exclusions=workflow_sync_exclusions(old_plan))

    target_files: list[str] = []
    if scope_arg == "auto":
        if dry_run:
            output_fn("=== enhancement classification prompt ===")
            output_fn(
                build_enhance_classify_prompt(
                    request_text,
                    has_blueprint=has_blueprint,
                    plan_summary=_plan_summary(old_plan),
                    canonical_paths=_list_canonical_paths(root),
                )
            )
            return
        scope, rationale, target_files = classify_enhancement_scope(
            root,
            request_text,
            plan={**old_plan, "model": model} if missing_plan_for_process else old_plan,
            has_blueprint=has_blueprint,
            generator=generator,
        )
        output_fn(f"Classified enhancement scope: {scope}" + (f" ({rationale})" if rationale else ""))
    else:
        scope = scope_arg

    if missing_plan_for_process and scope != "process":
        load_plan(plan_path)

    if scope == "process":
        if not has_blueprint:
            raise WorkflowError(f"process enhancement requires {bp_path.name}, which was not found")
        current_bp_yaml = bp_path.read_text(encoding="utf-8")
        load_blueprint(bp_path)
        ingested = ingest_sop_files(sop_files, target=root) if sop_files else None
        bp_prompt = build_blueprint_enhance_prompt(current_bp_yaml, request_text, ingested)
        if dry_run:
            output_fn("=== blueprint enhancement prompt ===")
            output_fn(bp_prompt)
            return
        updated_bp = _run_yaml_generator(
            root, generator=generator, model=model, prompt=bp_prompt, label="blueprint enhancement"
        )
        validate_blueprint(updated_bp)
        proposed_bp_yaml = yaml.safe_dump(updated_bp, sort_keys=False, allow_unicode=True)
        bp_diff = unified_diff_text(current_bp_yaml, proposed_bp_yaml, bp_path.name)
        if bp_diff:
            output_fn(bp_diff)
        if not _confirm(f"Apply changes to {bp_path.name}?", approve=approve, input_fn=input_fn):
            output_fn("Enhancement cancelled; no files were changed.")
            return
        bp_path.write_text(proposed_bp_yaml, encoding="utf-8")

        original_plan_yaml = plan_path.read_text(encoding="utf-8") if plan_path.is_file() else None
        if plan_path.is_file():
            try:
                inc_prompt = build_workflow_plan_incremental_prompt(
                    original_plan_yaml, bp_diff or "(updated)", updated_bp
                )
                new_plan = _run_yaml_generator(
                    root, generator=generator, model=model, prompt=inc_prompt, label="incremental workflow-plan update"
                )
                validate_plan(new_plan)
                proposed_plan_yaml = yaml.safe_dump(new_plan, sort_keys=False, allow_unicode=True)
            except Exception:
                _restore_text_file(bp_path, current_bp_yaml)
                raise
            plan_diff = unified_diff_text(original_plan_yaml, proposed_plan_yaml, plan_path.name)
            if plan_diff:
                output_fn(plan_diff)
            if not _confirm(
                f"Apply incremental changes to {plan_path.name} and canonical files?", approve=approve, input_fn=input_fn
            ):
                output_fn(f"Updated {bp_path.name} only; {plan_path.name} was left unchanged.")
                return
            try:
                plan_path.write_text(proposed_plan_yaml, encoding="utf-8")
                reconcile_canonical_from_plan(
                    root, old_plan, new_plan, force=force, prune=prune, dry_run=dry_run, output_fn=output_fn
                )
            except Exception:
                _restore_text_file(bp_path, current_bp_yaml)
                _restore_text_file(plan_path, original_plan_yaml)
                raise
        else:
            try:
                synthesize_workflow_plan(
                    root, blueprint_arg=blueprint_arg, force=True, approve=True, output_fn=output_fn
                )
                new_plan = load_plan(plan_path)
                reconcile_canonical_from_plan(
                    root, old_plan, new_plan, force=force, prune=prune, dry_run=dry_run, output_fn=output_fn
                )
            except Exception:
                _restore_text_file(bp_path, current_bp_yaml)
                _restore_text_file(plan_path, original_plan_yaml)
                raise
        _sync_after_enhance(root, new_plan, output_fn)
        return

    if scope == "plan":
        current_plan_yaml = plan_path.read_text(encoding="utf-8")
        bp_yaml = bp_path.read_text(encoding="utf-8") if has_blueprint else None
        plan_prompt = build_plan_enhance_prompt(current_plan_yaml, request_text, bp_yaml)
        if dry_run:
            output_fn("=== workflow-plan enhancement prompt ===")
            output_fn(plan_prompt)
            return
        new_plan = _run_yaml_generator(
            root, generator=generator, model=model, prompt=plan_prompt, label="workflow-plan enhancement"
        )
        validate_plan(new_plan)
        proposed_plan_yaml = yaml.safe_dump(new_plan, sort_keys=False, allow_unicode=True)
        plan_diff = unified_diff_text(current_plan_yaml, proposed_plan_yaml, plan_path.name)
        if plan_diff:
            output_fn(plan_diff)
        if not _confirm(f"Apply changes to {plan_path.name} and reconcile canonical files?", approve=approve, input_fn=input_fn):
            output_fn("Enhancement cancelled; no files were changed.")
            return
        try:
            plan_path.write_text(proposed_plan_yaml, encoding="utf-8")
            reconcile_canonical_from_plan(
                root, old_plan, new_plan, force=force, prune=prune, dry_run=dry_run, output_fn=output_fn
            )
        except Exception:
            _restore_text_file(plan_path, current_plan_yaml)
            raise
        _sync_after_enhance(root, new_plan, output_fn)
        return

    if not target_files and dry_run:
        output_fn("=== enhancement classification prompt ===")
        output_fn(
            build_enhance_classify_prompt(
                request_text,
                has_blueprint=has_blueprint,
                plan_summary=_plan_summary(old_plan),
                canonical_paths=_list_canonical_paths(root),
            )
        )
        return
    if not target_files:
        _, _, target_files = classify_enhancement_scope(
            root, request_text, plan=old_plan, has_blueprint=has_blueprint, generator=generator
        )
    if not target_files:
        raise WorkflowError("could not determine target canonical file(s); pass --file explicitly")
    if not dry_run:
        output_fn("Target canonical file(s): " + ", ".join(target_files))
        if not _confirm("Enhance these canonical file(s) and sync?", approve=approve, input_fn=input_fn):
            output_fn("Enhancement cancelled; no files were changed.")
            return
    enhance_canonical_files(
        root,
        file_args=target_files,
        instructions_label=instructions_label,
        instructions=request_text,
        workflow_plan=old_plan,
        dry_run=dry_run,
        force=force,
        protect_existing=True,
    )
