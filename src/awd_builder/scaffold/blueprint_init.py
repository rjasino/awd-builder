"""Synthesize workflow-plan.yaml from an approved blueprint.yaml."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import yaml

from ..core.constants import BLUEPRINT_FILE, PLAN_FILE
from ..core.errors import WorkflowError
from ..core.process import run_agent
from ..plan.exclusions import workflow_generator, workflow_harnesses
from ..plan.loader import load_blueprint, resolve_blueprint_file
from ..plan.validation import validate_plan
from .interview import INTERVIEW_TIMEOUT_SECONDS, extract_yaml_text
from .prompts import build_workflow_plan_from_blueprint_prompt


def synthesize_workflow_plan(
    target: Path | str,
    *,
    blueprint_arg: str | None = None,
    dry_run: bool = False,
    force: bool = False,
    approve: bool = False,
    output_fn: Callable[[str], None] = print,
) -> Path | None:
    """Synthesize workflow-plan.yaml from an approved blueprint.yaml."""
    root = Path(target)
    bp_path = resolve_blueprint_file(root, blueprint_arg)
    if not bp_path.is_file():
        raise WorkflowError(f"blueprint file not found: {bp_path}")

    dest = root / PLAN_FILE
    if dest.exists() and not force and not dry_run:
        raise WorkflowError(f"{dest} already exists (use --force to overwrite)")

    blueprint = load_blueprint(bp_path)
    sop = blueprint["sop"]
    open_questions = list(sop.get("open_questions") or [])
    if open_questions:
        raise WorkflowError(
            "blueprint has unresolved open_questions; resolve them before running scaffold init: "
            + "; ".join(open_questions)
        )
    persist_approval = approve and not sop.get("blueprint_approved", False)
    if not sop.get("blueprint_approved", False):
        if approve:
            sop["blueprint_approved"] = True
        else:
            raise WorkflowError(
                f"{bp_path.name} is not approved; set sop.blueprint_approved: true or pass --approve"
            )

    try:
        blueprint_rel = bp_path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        blueprint_rel = blueprint_arg or BLUEPRINT_FILE

    prompt = build_workflow_plan_from_blueprint_prompt(blueprint, blueprint_rel=blueprint_rel)
    if dry_run:
        output_fn("=== workflow-plan synthesis prompt ===")
        output_fn(prompt)
        return None

    generator = workflow_generator(blueprint)
    model = blueprint.get("model")
    returncode, stdout, stderr = run_agent(
        generator,
        prompt,
        root,
        write=False,
        timeout=INTERVIEW_TIMEOUT_SECONDS,
        model=model,
    )
    if returncode != 0:
        detail = (stderr or stdout).strip()[-800:]
        raise WorkflowError(f"workflow-plan synthesis failed ({returncode}): {detail}")

    yaml_text = extract_yaml_text(stdout)
    try:
        plan: Any = yaml.safe_load(yaml_text)
    except yaml.YAMLError as error:
        raise WorkflowError(f"generator returned invalid YAML: {error}") from error
    if not isinstance(plan, dict):
        raise WorkflowError("generator output must be a YAML mapping")

    plan.pop("sop", None)
    plan["name"] = plan.get("name") or blueprint["name"]
    plan["generator"] = generator
    plan["harnesses"] = workflow_harnesses(blueprint)
    if model and not plan.get("model"):
        plan["model"] = model
    plan["blueprint"] = blueprint_rel

    validate_plan(plan)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(yaml.safe_dump(plan, sort_keys=False, allow_unicode=True), encoding="utf-8")
    if persist_approval:
        bp_path.write_text(yaml.safe_dump(blueprint, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return dest
