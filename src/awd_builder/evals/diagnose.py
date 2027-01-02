"""Failure diagnosis workflow for saved routing eval runs."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from ..core.constants import GENERATOR_NAMES
from ..core.errors import WorkflowError
from ..core.report import get_reporter
from ..plan.exclusions import workflow_eval_exclusions, workflow_generator, workflow_harnesses
from ..plan.loader import load_plan
from ..plan.model import resolve_generator_model
from ..sync.engine import ensure_canonical_layout
from .analysis import analyze_in_isolation
from .components import DEFAULT_RESULTS_FILE, component_drift, load_canonical_components
from .report import (
    DEFAULT_SUMMARY_FILE,
    default_harness_results_path,
    default_harness_summary_path,
    resolve_eval_set_path,
    save_summary,
)


def _diagnose_paths(target: Path, args: Any) -> tuple[Path, Path, Path, Path]:
    plan_path = (target / args.plan).resolve()
    eval_set = getattr(args, "eval_set", "frozen") or "frozen"
    if eval_set == "holdout":
        raise WorkflowError(
            "automatic failure diagnosis is disabled for the holdout set to avoid overfitting"
        )
    harness = getattr(args, "harness", None)
    evals_rel = resolve_eval_set_path(eval_set, getattr(args, "evals", None))
    evals_path = (target / evals_rel).resolve()
    results_arg = getattr(args, "results", None) or (
        default_harness_results_path(harness, eval_set) if harness else DEFAULT_RESULTS_FILE
    )
    summary_arg = getattr(args, "summary", None) or (
        default_harness_summary_path(harness, eval_set) if harness else DEFAULT_SUMMARY_FILE
    )
    results_path = (target / results_arg).resolve()
    summary_path = (target / summary_arg).resolve()
    if summary_path in (plan_path, evals_path, results_path):
        raise WorkflowError("the summary output must not overwrite the plan, eval cases, or results JSON")
    return plan_path, evals_path, results_path, summary_path


def diagnose(args: Any) -> int:
    """Analyze failed cases from a saved routing eval run."""
    reporter = get_reporter()
    target = Path(args.path).resolve()
    plan_path, evals_path, results_path, summary_path = _diagnose_paths(target, args)
    plan = load_plan(plan_path)
    ensure_canonical_layout(target)
    inventory = load_canonical_components(target, plan)
    if not results_path.is_file():
        raise WorkflowError(
            f"results file not found: {results_path}; run `awd-builder evals run --harness <harness>` first"
        )
    try:
        payload = json.loads(results_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise WorkflowError(f"could not read eval results {results_path}: {error}") from error
    if not isinstance(payload, dict) or payload.get("format") != "awd-builder-routing-eval-results":
        raise WorkflowError(f"invalid routing eval results file: {results_path}")
    if not isinstance(payload.get("results"), list) or not isinstance(payload.get("summary"), dict):
        raise WorkflowError(f"invalid routing eval results file: {results_path}")
    if payload.get("tool") not in GENERATOR_NAMES:
        raise WorkflowError(f"results file has unsupported generator metadata: {payload.get('tool')!r}")
    if payload.get("eval_set") == "holdout":
        raise WorkflowError(
            "automatic failure diagnosis is disabled for holdout results to avoid overfitting"
        )

    differences = component_drift(target, payload.get("components"), plan)
    context_notes = []
    if differences:
        context_notes.append(
            "Canonical component files differ from the snapshot recorded in results.json; "
            "this diagnosis uses the current files: " + ", ".join(differences)
        )
    if payload.get("eval_exclusions", []) != list(workflow_eval_exclusions(plan)):
        context_notes.append(
            "Workflow eval exclusions changed since this run; diagnosis uses the exclusions in workflow-plan.yaml."
        )
    if (
        payload.get("tool") != workflow_generator(plan)
        or payload.get("generator_model") != resolve_generator_model(plan)
    ):
        context_notes.append(
            "Generator settings changed since the run; diagnosis uses the generator and model recorded in results.json."
        )
    try:
        current_evals_digest = hashlib.sha256(evals_path.read_bytes()).hexdigest()
        if payload.get("evals_sha256") and payload["evals_sha256"] != current_evals_digest:
            context_notes.append("The routing eval file changed since this results report was created.")
    except OSError as error:
        raise WorkflowError(f"could not read eval cases {evals_path}: {error}") from error

    failed = payload["summary"].get("failed", 0)
    analysis = None
    analysis_error = None
    if failed:
        diagnosis_plan = {
            "name": payload.get("workflow", plan["name"]),
            "generator": payload.get("tool", workflow_generator(plan)),
            "harnesses": payload.get("harnesses", workflow_harnesses(plan)),
            "model": payload.get("generator_model"),
            "evals": {"exclude": payload.get("eval_exclusions", [])},
        }
        analysis, analysis_error = analyze_in_isolation(
            target,
            diagnosis_plan,
            evals_path,
            results_path,
            payload,
            inventory,
            args.timeout,
            generator=payload.get("tool"),
            model=payload.get("generator_model"),
        )
        if analysis_error:
            reporter.warn(f"failure analysis unavailable: {analysis_error}")

    save_summary(
        summary_path,
        payload,
        analysis=analysis,
        analysis_error=analysis_error,
        context_note=" ".join(context_notes) if context_notes else None,
    )
    reporter.info(f"summary saved to {summary_path}")
    if not failed:
        reporter.info("all routing cases passed; no failure diagnosis was needed")
    return 0
