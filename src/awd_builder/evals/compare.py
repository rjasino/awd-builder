"""Cross-harness routing eval comparison matrix aggregation and formatting."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from ..core.constants import EVAL_RESULTS_DIR, PLAN_FILE
from ..core.errors import WorkflowError
from ..core.report import get_reporter
from ..plan.loader import load_plan
from ..sync.engine import ensure_canonical_layout
from .components import load_canonical_components, snapshot_components
from .report import markdown_cell, resolve_eval_set_path


def _is_matching_run_payload(payload: Any) -> bool:
    return (
        isinstance(payload, dict)
        and payload.get("format") == "awd-builder-routing-eval-results"
        and isinstance(payload.get("results"), list)
        and isinstance(payload.get("summary"), dict)
    )


def load_saved_runs(
    target: Path | str,
    *,
    eval_set: str = "frozen",
    results_dir: str | Path = EVAL_RESULTS_DIR,
) -> list[dict[str, Any]]:
    """Load saved routing eval run payloads for the given eval set.

    Reads JSON files under `results_dir` (excluding `.outcomes.json`) and, for
    `frozen`, also includes a legacy `evals/results.json` file if its harness
    is not already represented in `results_dir`.
    """
    root = Path(target).resolve()
    res_dir = (root / results_dir).resolve()
    loaded: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str | None]] = set()

    candidates: list[Path] = []
    if res_dir.is_dir():
        for path in sorted(res_dir.glob("*.json")):
            if path.name.endswith(".outcomes.json"):
                continue
            candidates.append(path)

    for path in candidates:
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            raise WorkflowError(f"could not read eval results {path}: {error}") from error
        if not _is_matching_run_payload(payload):
            continue
        run_set = payload.get("eval_set", "frozen")
        if run_set != eval_set:
            continue
        harness = str(payload.get("eval_harness") or payload.get("tool") or path.stem)
        model = payload.get("model")
        seen_keys.add((harness, model))
        loaded.append({"path": path, "payload": payload})

    if eval_set == "frozen":
        legacy_path = root / "evals" / "results.json"
        if legacy_path.is_file():
            try:
                legacy_payload = json.loads(legacy_path.read_text(encoding="utf-8"))
            except (OSError, UnicodeError, json.JSONDecodeError) as error:
                raise WorkflowError(f"could not read eval results {legacy_path}: {error}") from error
            if _is_matching_run_payload(legacy_payload):
                harness = str(legacy_payload.get("eval_harness") or legacy_payload.get("tool") or "legacy")
                model = legacy_payload.get("model")
                if (harness, model) not in seen_keys:
                    loaded.append({"path": legacy_path, "payload": legacy_payload})

    if not loaded:
        raise WorkflowError(
            f"no saved routing eval results found for set '{eval_set}' under {res_dir}"
        )
    return loaded


def _compute_staleness(
    payload: dict[str, Any],
    *,
    evals_sha256: str | None,
    current_components: dict[str, Any] | None,
) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    if evals_sha256 and payload.get("evals_sha256") and payload["evals_sha256"] != evals_sha256:
        reasons.append("eval file changed")
    if current_components is not None and isinstance(payload.get("components"), dict):
        if payload["components"] != current_components:
            reasons.append("canonical components changed")
    return bool(reasons), reasons


def _detection_summary(results: list[dict[str, Any]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for case in results:
        trials = case.get("trial_results")
        if isinstance(trials, list) and trials:
            for trial in trials:
                src = str(trial.get("detection_source") or "self-report")
                counts[src] = counts.get(src, 0) + 1
        else:
            src = str(case.get("detection_source") or "self-report")
            counts[src] = counts.get(src, 0) + 1
    return counts


def build_comparison_matrix(
    target: Path | str,
    runs: list[dict[str, Any]],
    *,
    eval_set: str = "frozen",
    evals_sha256: str | None = None,
    current_components: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Aggregate saved runs into a route × harness × model comparison matrix."""
    del target  # reserved for future relative path formatting
    columns: list[dict[str, Any]] = []
    routes: dict[str, dict[str, dict[str, Any]]] = {}
    overall: list[dict[str, Any]] = []

    for entry in runs:
        payload = entry["payload"]
        harness = str(payload.get("eval_harness") or payload.get("tool") or "unknown")
        model = payload.get("model")
        col_key = f"{harness}@{model}" if model else harness
        stale, stale_reasons = _compute_staleness(
            payload,
            evals_sha256=evals_sha256,
            current_components=current_components,
        )
        detection_sources = _detection_summary(payload.get("results", []))
        columns.append({
            "key": col_key,
            "harness": harness,
            "model": model,
            "run_at": payload.get("run_at"),
            "eval_set": payload.get("eval_set", eval_set),
            "trials": payload.get("trials", 1),
            "version": payload.get("version", 1),
            "stale": stale,
            "stale_reasons": stale_reasons,
            "detection_sources": detection_sources,
        })

        per_route: dict[str, dict[str, Any]] = {}
        for case in payload.get("results", []):
            route = str(case.get("route") or case.get("expected") or "unknown")
            bucket = per_route.setdefault(
                route,
                {"passed_count": 0, "total_trials": 0, "gate_passed": True, "detection_sources": {}},
            )
            trials = int(case.get("trials", 1))
            passed_count = int(case.get("passed_count", 1 if case.get("passed") else 0))
            gate_passed = bool(case.get("gate_passed", case.get("passed", False)))
            bucket["passed_count"] += passed_count
            bucket["total_trials"] += trials
            bucket["gate_passed"] = bucket["gate_passed"] and gate_passed
            trial_list = case.get("trial_results")
            if isinstance(trial_list, list) and trial_list:
                for trial in trial_list:
                    src = str(trial.get("detection_source") or "self-report")
                    bucket["detection_sources"][src] = bucket["detection_sources"].get(src, 0) + 1
            else:
                src = str(case.get("detection_source") or "self-report")
                bucket["detection_sources"][src] = bucket["detection_sources"].get(src, 0) + 1

        for route, stats in per_route.items():
            total_trials = stats["total_trials"]
            pass_rate = stats["passed_count"] / total_trials if total_trials else 0.0
            routes.setdefault(route, {})[col_key] = {
                "passed_count": stats["passed_count"],
                "total_trials": total_trials,
                "pass_rate": pass_rate,
                "gate_passed": stats["gate_passed"],
                "detection_sources": stats["detection_sources"],
            }

        summary = payload.get("summary", {})
        overall.append({
            "key": col_key,
            "harness": harness,
            "model": model,
            "passed": summary.get("passed", 0),
            "total": summary.get("total", 0),
            "pass_rate": summary.get("pass_rate"),
            "gate_passed": summary.get("gate_passed", summary.get("failed", 0) == 0),
            "stale": stale,
        })

    return {
        "eval_set": eval_set,
        "columns": columns,
        "rows": {route: routes[route] for route in sorted(routes)},
        "overall": overall,
    }


def format_comparison_markdown(matrix: dict[str, Any]) -> str:
    """Format a comparison matrix dictionary as a Markdown report."""
    columns = matrix["columns"]
    headers = ["Route"]
    for col in columns:
        label = col["harness"]
        if col.get("model"):
            label = f"{label} ({col['model']})"
        if col.get("stale"):
            label = f"{label} [STALE]"
        headers.append(markdown_cell(label))

    lines = [
        "# Routing Eval Comparison Matrix",
        "",
        f"- Eval set: `{matrix.get('eval_set', 'frozen')}`",
        f"- Harnesses compared: `{len(columns)}`",
        "",
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]

    for route, col_map in matrix["rows"].items():
        cells = [f"`{markdown_cell(route)}`"]
        for col in columns:
            stats = col_map.get(col["key"])
            if not stats:
                cells.append("—")
                continue
            pct = stats["pass_rate"] * 100.0
            status = "PASS" if stats["gate_passed"] else "FAIL"
            cells.append(f"{status} {pct:.0f}% ({stats['passed_count']}/{stats['total_trials']})")
        lines.append("| " + " | ".join(cells) + " |")

    overall_by_key = {item["key"]: item for item in matrix["overall"]}
    overall_cells = ["**Overall**"]
    for col in columns:
        item = overall_by_key.get(col["key"])
        if not item:
            overall_cells.append("—")
            continue
        status = "PASS" if item["gate_passed"] else "FAIL"
        overall_cells.append(f"**{status}** ({item['passed']}/{item['total']})")
    lines.append("| " + " | ".join(overall_cells) + " |")

    lines.extend(("", "## Run Details", ""))
    for col in columns:
        stale_note = f" — **STALE** ({', '.join(col['stale_reasons'])})" if col["stale"] else ""
        src_parts = ", ".join(f"{k}: {v}" for k, v in sorted(col["detection_sources"].items())) or "none"
        lines.append(
            f"- `{col['key']}`: run at `{col.get('run_at') or 'unknown'}`, "
            f"trials=`{col.get('trials', 1)}`, sources=`{src_parts}`{stale_note}"
        )
    lines.append("")
    return "\n".join(lines)


def write_comparison_report(path: Path, matrix: dict[str, Any]) -> Path:
    """Write the Markdown comparison matrix to disk."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(format_comparison_markdown(matrix), encoding="utf-8")
    except OSError as error:
        raise WorkflowError(f"could not save comparison report to {path}: {error}") from error
    return path


def compare(args: Any) -> int:
    """Aggregate saved per-harness routing eval runs into a comparison matrix."""
    reporter = get_reporter()
    target = Path(args.path).resolve()
    eval_set = getattr(args, "eval_set", "frozen") or "frozen"
    results_dir = getattr(args, "results_dir", EVAL_RESULTS_DIR) or EVAL_RESULTS_DIR
    runs = load_saved_runs(target, eval_set=eval_set, results_dir=results_dir)

    evals_sha256 = None
    evals_rel = resolve_eval_set_path(eval_set, getattr(args, "evals", None))
    evals_path = (target / evals_rel).resolve()
    if evals_path.is_file():
        try:
            evals_sha256 = hashlib.sha256(evals_path.read_bytes()).hexdigest()
        except OSError:
            evals_sha256 = None

    current_components = None
    plan_path = (target / getattr(args, "plan", PLAN_FILE)).resolve()
    if plan_path.is_file():
        try:
            plan = load_plan(plan_path)
            ensure_canonical_layout(target)
            inventory = load_canonical_components(target, plan)
            current_components = snapshot_components(target, inventory)
        except (WorkflowError, OSError):
            current_components = None

    matrix = build_comparison_matrix(
        target,
        runs,
        eval_set=eval_set,
        evals_sha256=evals_sha256,
        current_components=current_components,
    )

    output_arg = getattr(args, "output", None)
    if output_arg:
        out_path = (target / output_arg).resolve()
        write_comparison_report(out_path, matrix)
        reporter.info(f"comparison saved to {out_path}")

    if getattr(args, "as_json", False):
        print(json.dumps(matrix, indent=2, ensure_ascii=False))
    elif not output_arg:
        print(format_comparison_markdown(matrix))
    return 0
