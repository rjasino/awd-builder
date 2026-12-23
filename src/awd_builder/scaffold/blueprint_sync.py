"""Incremental Layer 1 (SOP) -> Layer 2 (Blueprint) drift detection and reconciliation."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from pathlib import Path
from typing import Any

import yaml

from ..core.errors import WorkflowError
from ..core.process import run_agent
from ..plan.exclusions import workflow_generator
from ..plan.model import resolve_generator_model
from ..plan.loader import load_blueprint, resolve_blueprint_file
from ..plan.validation import validate_blueprint
from .interview import INTERVIEW_TIMEOUT_SECONDS, extract_yaml_text, review_blueprint
from .manifest import unified_diff_text
from .prompts import build_blueprint_update_prompt
from .sop_ingest import check_multimodal_support, ingest_sop_files


def detect_sop_drift(
    target: Path | str,
    plan: dict[str, Any],
    *,
    extra_sop_files: list[Path | str] | None = None,
) -> str:
    """Return 'unchanged', 'modified', or raise WorkflowError if a tracked SOP source is missing."""
    root = Path(target)
    sop = plan.get("sop") or {}
    sources = sop.get("sources") or []
    if extra_sop_files:
        return "modified"
    if not sources:
        source_file = sop.get("source_file")
        if source_file and not (root / source_file).is_file():
            raise WorkflowError(f"tracked SOP source missing: {source_file}")
        return "modified" if source_file else "unchanged"

    for entry in sources:
        rel = entry["path"]
        path = root / rel
        if not path.is_file():
            raise WorkflowError(f"tracked SOP source missing: {rel}")
        current_sha = hashlib.sha256(path.read_bytes()).hexdigest()
        if current_sha != entry.get("sha256"):
            return "modified"
    return "unchanged"


def sync_blueprint(
    target: Path | str,
    *,
    plan_path: Path | str | None = None,
    extra_sop_files: list[Path | str] | None = None,
    dry_run: bool = False,
    approve: bool = False,
    input_fn: Callable[[str], str] = input,
    output_fn: Callable[[str], None] = print,
) -> bool:
    """Detect SOP drift and propose a reviewable Layer 2 blueprint diff. Return True if updated."""
    root = Path(target)
    resolved_plan_path = Path(plan_path) if plan_path else resolve_blueprint_file(root)
    plan = load_blueprint(resolved_plan_path)
    sop = plan.get("sop")
    if not isinstance(sop, dict):
        raise WorkflowError(f"{resolved_plan_path} has no 'sop' section to synchronize")

    drift = detect_sop_drift(root, plan, extra_sop_files=extra_sop_files)
    if drift == "unchanged":
        output_fn("Blueprint is up to date with SOP sources.")
        return False

    source_paths: list[Path | str] = [root / entry["path"] for entry in (sop.get("sources") or [])]
    if not source_paths and sop.get("source_file"):
        source_paths.append(root / sop["source_file"])
    for extra in extra_sop_files or []:
        extra_path = Path(extra)
        if extra_path not in source_paths:
            source_paths.append(extra_path)
    if not source_paths:
        raise WorkflowError("no SOP source files are linked to this blueprint")

    ingested = ingest_sop_files(source_paths, target=root)
    tracked_kinds = {entry["path"]: entry.get("kind") for entry in (sop.get("sources") or [])}
    for source in ingested["sources"]:
        if tracked_kinds.get(source["path"]):
            source["kind"] = tracked_kinds[source["path"]]
    generator = workflow_generator(plan)
    for warning in check_multimodal_support(generator, ingested):
        output_fn(f"warning: {warning}")

    current_yaml = resolved_plan_path.read_text(encoding="utf-8")
    prompt = build_blueprint_update_prompt(current_yaml, ingested)
    if dry_run:
        output_fn("=== blueprint sync prompt ===")
        output_fn(prompt)
        return False

    returncode, stdout, stderr = run_agent(
        generator,
        prompt,
        root,
        write=False,
        timeout=INTERVIEW_TIMEOUT_SECONDS,
        model=resolve_generator_model(plan),
    )
    if returncode != 0:
        detail = (stderr or stdout).strip()[-800:]
        raise WorkflowError(f"blueprint sync failed ({returncode}): {detail}")

    yaml_text = extract_yaml_text(stdout)
    try:
        updated = yaml.safe_load(yaml_text)
    except yaml.YAMLError as error:
        raise WorkflowError(f"generator returned invalid YAML: {error}") from error
    if not isinstance(updated, dict) or not isinstance(updated.get("sop"), dict):
        raise WorkflowError("generator output must be a blueprint YAML mapping with 'sop'")

    updated_sop = updated["sop"]
    updated = dict(plan)
    updated["sop"] = updated_sop
    updated_sop["sources"] = ingested["sources"]
    updated_sop["blueprint_approved"] = False
    review_blueprint(updated, input_fn=input_fn, output_fn=output_fn, approve=approve, target=root)

    proposed_yaml = yaml.safe_dump(updated, sort_keys=False, allow_unicode=True)
    diff = unified_diff_text(current_yaml, proposed_yaml, resolved_plan_path.name)
    if diff:
        output_fn(diff)

    validate_blueprint(updated)
    if not updated["sop"].get("blueprint_approved", False):
        output_fn("Blueprint proposal was not approved; existing blueprint was left unchanged.")
        return False
    resolved_plan_path.write_text(proposed_yaml, encoding="utf-8")
    return True
