"""Routing eval JSON results and Markdown summary reporting."""

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

from ..core.constants import (
    EVAL_COMPARISON_FILE,
    EVAL_RESULTS_DIR,
    EVAL_SET_FILES,
    EVAL_SETS,
)
from ..core.errors import WorkflowError
from ..plan.exclusions import workflow_eval_exclusions, workflow_generator, workflow_harnesses
from ..plan.model import resolve_generator_model
from .components import snapshot_components

DEFAULT_SUMMARY_FILE = "evals/results.md"


def resolve_eval_set_path(eval_set: str = "frozen", explicit_path: str | None = None) -> str:
    """Return the relative eval case YAML path for a named set or explicit override."""
    if explicit_path:
        return explicit_path
    if eval_set not in EVAL_SET_FILES:
        raise WorkflowError(
            f"unsupported eval set '{eval_set}'; choose from: {', '.join(EVAL_SETS)}"
        )
    return EVAL_SET_FILES[eval_set]


def _set_suffix(eval_set: str = "frozen") -> str:
    if eval_set not in EVAL_SETS:
        raise WorkflowError(
            f"unsupported eval set '{eval_set}'; choose from: {', '.join(EVAL_SETS)}"
        )
    return "" if eval_set == "frozen" else f".{eval_set}"


def default_harness_results_path(harness: str, eval_set: str = "frozen") -> str:
    """Return the default relative JSON results path for a harness and eval set."""
    return f"{EVAL_RESULTS_DIR}/{harness}{_set_suffix(eval_set)}.json"


def default_harness_summary_path(harness: str, eval_set: str = "frozen") -> str:
    """Return the default relative Markdown summary path for a harness and eval set."""
    return f"{EVAL_RESULTS_DIR}/{harness}{_set_suffix(eval_set)}.md"


def default_harness_outcomes_path(harness: str) -> str:
    """Return the default relative JSON results path for a harness's outcome evals."""
    return f"{EVAL_RESULTS_DIR}/{harness}.outcomes.json"


def default_comparison_path(eval_set: str = "frozen") -> str:
    """Return the default relative Markdown comparison path for an eval set."""
    if eval_set == "frozen":
        return EVAL_COMPARISON_FILE
    return f"{EVAL_RESULTS_DIR}/comparison.{eval_set}.md"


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


def confidence_note(total_trials: int, total_failures: int) -> str | None:
    """Return a concise statistical confidence note using the rule of three for small samples."""
    if total_trials <= 0:
        return None
    if total_failures == 0:
        upper_bound = min(100.0, (3.0 / total_trials) * 100.0)
        if total_trials < 60:
            return (
                f"With {total_trials} trial(s) and 0 failures, the true failure rate could still be "
                f"up to ~{upper_bound:.0f}% (95% confidence, rule of three)."
            )
        return (
            f"With {total_trials} trials and 0 failures, the 95% confidence upper bound on the "
            f"true failure rate is ~{upper_bound:.1f}%."
        )
    if total_trials < 20:
        return (
            f"Small sample ({total_trials} trial(s)): run more trials (3-5 per case or 60+ total) "
            "for tighter confidence on pass rates."
        )
    return None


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
    eval_set="frozen",
    trials=1,
    threshold=90.0,
    critical_threshold=100.0,
):
    """Write routing eval results JSON to disk and return the payload dict."""
    passed = sum(1 for result in results if result.get("gate_passed", result["passed"]))
    total_trials = sum(int(result.get("trials", 1)) for result in results)
    passed_trials = sum(
        int(result.get("passed_count", 1 if result["passed"] else 0)) for result in results
    )
    failed_trials = total_trials - passed_trials
    critical_failed = sum(
        1
        for result in results
        if result.get("critical") and not result.get("gate_passed", result["passed"])
    )
    gate_passed = passed == len(results)
    if evals_sha256 is None:
        try:
            evals_sha256 = hashlib.sha256((Path(target) / evals_path).read_bytes()).hexdigest()
        except OSError as error:
            raise WorkflowError(f"could not snapshot eval cases {evals_path}: {error}") from error
    payload = {
        "format": "awd-builder-routing-eval-results",
        "version": 2,
        "run_at": datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "workflow": plan["name"],
        "tool": workflow_generator(plan),
        "harnesses": workflow_harnesses(plan),
        "eval_exclusions": list(workflow_eval_exclusions(plan)),
        "eval_set": eval_set,
        "eval_harness": eval_harness,
        "model": eval_model,
        "generator_model": resolve_generator_model(plan),
        "trials": trials,
        "thresholds": {
            "standard": float(threshold),
            "critical": float(critical_threshold),
        },
        "components": component_snapshot or snapshot_components(target, inventory),
        "evals_file": str(evals_path),
        "evals_sha256": evals_sha256,
        "summary": {
            "total": len(results),
            "passed": passed,
            "failed": len(results) - passed,
            "total_trials": total_trials,
            "passed_trials": passed_trials,
            "failed_trials": failed_trials,
            "pass_rate": (passed_trials / total_trials) if total_trials else 0.0,
            "gate_passed": gate_passed,
            "critical_failed": critical_failed,
            "confidence_note": confidence_note(total_trials, failed_trials),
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
    trials_per_case = payload.get("trials", 1)
    thresholds = payload.get("thresholds") or {}
    lines = [
        "# Routing Eval Results",
        "",
        f"- Workflow: `{payload['workflow']}`",
        f"- Eval set: `{payload.get('eval_set', 'frozen')}`",
        f"- Generator: `{payload['tool']}`",
        f"- Evaluated harness: `{payload.get('eval_harness') or 'legacy generator runtime'}`",
        f"- Harnesses: `{', '.join(payload['harnesses'])}`",
        f"- Eval model: `{payload.get('model') or 'harness default'}`",
        f"- Generator model: `{payload.get('generator_model') or 'generator default'}`",
        f"- Trials per case: `{trials_per_case}`",
    ]
    if thresholds:
        lines.append(
            f"- Thresholds: standard `{thresholds.get('standard', 90.0):.0f}%`, "
            f"critical `{thresholds.get('critical', 100.0):.0f}%`"
        )
    lines.extend((
        f"- Excluded routes: `{', '.join(payload.get('eval_exclusions', [])) or 'none'}`",
        f"- Run at: `{payload['run_at']}`",
        f"- Cases: `{total}` total, `{summary['passed']}` passed, `{failed}` failed",
    ))
    if "total_trials" in summary:
        rate_pct = summary.get("pass_rate", 0.0) * 100.0
        lines.append(
            f"- Trials: `{summary['total_trials']}` total, "
            f"`{summary.get('passed_trials', 0)}` passed, "
            f"`{summary.get('failed_trials', 0)}` failed ({rate_pct:.1f}%)"
        )
    lines.extend((
        "",
        "## Status",
        "",
    ))
    if failed:
        crit = summary.get("critical_failed", 0)
        crit_note = f" (including {crit} critical)" if crit else ""
        lines.append(
            f"**FAILED** — {failed} of {total} routing {case_word} failed{crit_note}."
        )
    else:
        lines.append(
            f"All {total} routing {case_word} completed successfully."
        )

    note = summary.get("confidence_note")
    if note:
        lines.extend(("", f"> **Confidence note:** {note}"))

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
            case_trials = result.get("trials", 1)
            case_passed = result.get("passed_count", 1 if result["passed"] else 0)
            case_rate = result.get("pass_rate", 1.0 if result["passed"] else 0.0) * 100.0
            lines.extend((
                "",
                f"### `{result['id']}`",
                "",
                f"- Expected: `{result['expected']}`",
                f"- Actual: `{actual}`",
                f"- Pass rate: `{case_passed}/{case_trials}` ({case_rate:.0f}%)",
            ))
            if result.get("critical"):
                lines.append("- Critical: `true`")
            if result.get("detection_source"):
                lines.append(f"- Detection source: `{result['detection_source']}`")
            if result.get("mismatch_flagged"):
                lines.append("- Mismatch: trace route disagreed with self-reported `ROUTE:` line")
            lines.extend((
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
        "| Case | Status | Pass Rate | Expected | Actual | Source |",
        "| --- | --- | --- | --- | --- | --- |",
    ))
    for result in payload["results"]:
        actual = result["actual"] or "no route"
        case_trials = result.get("trials", 1)
        case_passed = result.get("passed_count", 1 if result["passed"] else 0)
        case_rate = result.get("pass_rate", 1.0 if result["passed"] else 0.0) * 100.0
        source = result.get("detection_source") or "self-report"
        if result.get("mismatch_flagged"):
            source = f"{source} (mismatch)"
        lines.append(
            f"| {markdown_cell(result['id'])} | "
            f"{'PASS' if result['passed'] else 'FAIL'} | "
            f"{case_passed}/{case_trials} ({case_rate:.0f}%) | "
            f"{markdown_cell(result['expected'])} | "
            f"{markdown_cell(actual)} | "
            f"{markdown_cell(source)} |"
        )
    lines.append("")

    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(lines), encoding="utf-8")
    except OSError as error:
        raise WorkflowError(f"could not save eval summary to {path}: {error}") from error
