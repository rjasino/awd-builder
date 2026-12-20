"""Routing eval JSON results and Markdown summary reporting."""

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from ..core.errors import WorkflowError
from ..plan.exclusions import workflow_eval_exclusions, workflow_generator, workflow_harnesses
from ..plan.model import resolve_generator_model
from .components import DEFAULT_RESULTS_FILE, snapshot_components

DEFAULT_SUMMARY_FILE = "evals/results.md"


def summarize_outcome_sop_coverage(results):
    """Aggregate outcome evaluation results by case_type, sop_step, and escalation expectations."""
    by_case_type = {}
    by_sop_step = {}
    escalation_cases = {"total": 0, "passed": 0}
    gate_actions = {}

    for item in results:
        case_type = item.get("case_type") or "normal"
        type_bucket = by_case_type.setdefault(case_type, {"total": 0, "passed": 0, "failed": 0})
        type_bucket["total"] += 1
        type_bucket["passed" if item.get("passed") else "failed"] += 1

        sop_step = item.get("sop_step")
        if sop_step:
            step_bucket = by_sop_step.setdefault(sop_step, {"total": 0, "passed": 0, "failed": 0})
            step_bucket["total"] += 1
            step_bucket["passed" if item.get("passed") else "failed"] += 1

        if item.get("expected_escalation"):
            escalation_cases["total"] += 1
            if item.get("passed"):
                escalation_cases["passed"] += 1

        gate_action = item.get("expected_gate_action")
        if gate_action:
            gate_bucket = gate_actions.setdefault(gate_action, {"total": 0, "passed": 0, "failed": 0})
            gate_bucket["total"] += 1
            gate_bucket["passed" if item.get("passed") else "failed"] += 1

    return {
        "by_case_type": by_case_type,
        "by_sop_step": by_sop_step,
        "escalation": escalation_cases,
        "by_gate_action": gate_actions,
    }


def markdown_cell(value):
    """Escape a value for use inside a Markdown table cell."""
    return str(value).replace("|", "\\|").replace("\n", " ").strip()


def indented_block(value):
    """Indent text by 4 spaces for Markdown code/quote blocks."""
    text = str(value).strip()
    if not text:
        return ""
    return "\n".join(f"    {line}" for line in text.splitlines())


def failure_detail(result, limit=1200):
    """Format truncated stderr/stdout detail for a failed eval case."""
    detail = "\n".join(
        part for part in (result["stderr"].strip(), result["stdout"].strip()) if part
    ).strip()
    if len(detail) > limit:
        detail = detail[:limit] + "\n...[truncated]"
    return detail or "(no agent output)"


def save_results(
    path,
    plan,
    evals_path,
    results,
    *,
    eval_harness,
    eval_model,
    inventory,
    target,
    component_snapshot=None,
    evals_sha256=None,
):
    """Write routing eval results JSON to disk and return the payload dict."""
    passed = sum(result["passed"] for result in results)
    if evals_sha256 is None:
        try:
            evals_sha256 = hashlib.sha256((Path(target) / evals_path).read_bytes()).hexdigest()
        except OSError as error:
            raise WorkflowError(f"could not snapshot eval cases {evals_path}: {error}") from error
    payload = {
        "format": "awd-builder-routing-eval-results",
        "version": 1,
        "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "workflow": plan["name"],
        "tool": workflow_generator(plan),
        "harnesses": workflow_harnesses(plan),
        "eval_exclusions": list(workflow_eval_exclusions(plan)),
        "eval_harness": eval_harness,
        "model": eval_model,
        "generator_model": resolve_generator_model(plan),
        "components": component_snapshot or snapshot_components(target, inventory),
        "evals_file": str(evals_path),
        "evals_sha256": evals_sha256,
        "summary": {
            "total": len(results),
            "passed": passed,
            "failed": len(results) - passed,
        },
        "results": results,
    }
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    except OSError as error:
        raise WorkflowError(f"could not save eval results to {path}: {error}") from error
    return payload


def save_summary(path, payload, analysis=None, analysis_error=None, context_note=None):
    """Write a human-readable Markdown summary of routing eval results."""
    summary = payload["summary"]
    total = summary["total"]
    failed = summary["failed"]
    case_word = "case" if total == 1 else "cases"
    lines = [
        "# Routing Eval Results",
        "",
        f"- Workflow: `{payload['workflow']}`",
        f"- Generator: `{payload['tool']}`",
        f"- Evaluated harness: `{payload.get('eval_harness') or 'legacy generator runtime'}`",
        f"- Harnesses: `{', '.join(payload['harnesses'])}`",
        f"- Eval model: `{payload.get('model') or 'harness default'}`",
        f"- Generator model: `{payload.get('generator_model') or 'generator default'}`",
        f"- Excluded routes: `{', '.join(payload.get('eval_exclusions', [])) or 'none'}`",
        f"- Run at: `{payload['run_at']}`",
        f"- Cases: `{total}` total, `{summary['passed']}` passed, `{failed}` failed",
        "",
        "## Status",
        "",
    ]
    if failed:
        lines.append(
            f"**FAILED** — {failed} of {total} routing {case_word} failed."
        )
    else:
        lines.append(
            f"All {total} routing {case_word} completed successfully."
        )

    if analysis:
        lines.extend((
            "",
            "## Failure Analysis",
            "",
            "_Generated by the configured generator from the saved results._",
            "",
            analysis.strip(),
        ))
    if analysis_error:
        lines.extend((
            "",
            "## Failure Analysis",
            "",
            f"_Failure analysis unavailable: {analysis_error}_",
        ))
    if context_note:
        lines.extend(("", f"> **Context note:** {context_note}"))

    failed_results = [result for result in payload["results"] if not result["passed"]]
    if failed_results:
        lines.extend(("", "## Failed Cases"))
        for result in failed_results:
            actual = result["actual"] or "no route"
            lines.extend((
                "",
                f"### `{result['id']}`",
                "",
                f"- Expected: `{result['expected']}`",
                f"- Actual: `{actual}`",
                f"- Return code: `{result['returncode'] if result['returncode'] is not None else 'not run'}`",
                "",
                "**Prompt**",
                "",
            ))
            prompt_lines = result["prompt"].splitlines() or [""]
            lines.extend(f"> {line}" for line in prompt_lines)
            detail = "\n".join(
                part for part in (result["stderr"].strip(), result["stdout"].strip()) if part
            ).strip()
            if detail:
                lines.extend((
                    "",
                    "**Agent output**",
                    "",
                    indented_block(detail),
                ))

    lines.extend((
        "",
        "## All Cases",
        "",
        "| Case | Status | Expected | Actual |",
        "| --- | --- | --- | --- |",
    ))
    for result in payload["results"]:
        actual = result["actual"] or "no route"
        lines.append(
            f"| {markdown_cell(result['id'])} | "
            f"{'PASS' if result['passed'] else 'FAIL'} | "
            f"{markdown_cell(result['expected'])} | "
            f"{markdown_cell(actual)} |"
        )
    lines.append("")

    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(lines), encoding="utf-8")
    except OSError as error:
        raise WorkflowError(f"could not save eval summary to {path}: {error}") from error
