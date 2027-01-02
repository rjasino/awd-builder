# Data Model: Routing Evaluation Process Improvements

**Feature**: `009-routing-eval-improvements` | **Date**: 2027-01-02

## 1. Routing Case (`evals/routing.yaml`, `evals/holdout.yaml`, `evals/fresh.yaml`)

| Field | Type | Required | Default | Validation |
|-------|------|----------|---------|------------|
| `id` | `str` | Yes | — | Non-empty, unique within its eval set |
| `prompt` | `str` | Yes | — | Non-empty string |
| `expected` / `expect` | `str` | Yes | — | Canonical route `agent/<name>`, `skill/<name>`, `command/<name>`, or `none`. If both are provided they must match. |
| `route` | `str` | No | Inferred from `expected` | Canonical route ID or `none` |
| `type` | `str` | No | `"positive"` (or `"none"` if `expected == "none"`) | One of `"positive"`, `"paraphrase"`, `"near-miss"`, `"none"` |
| `critical` | `bool` | No | `False` | Strict boolean |
| `must_not` | `str \| list[str]` | No | `[]` | Normalized to list of canonical route IDs; must not contain `expected` |
| `status` | `str` | No | `"approved"` | One of `"approved"`, `"proposed"` |

## 2. Eval Set

| Set Name | Default Path | Gating Behavior | Modified by `evals init`? | Included in Failure Diagnosis? |
|----------|--------------|-----------------|---------------------------|-------------------------------|
| `frozen` | `evals/routing.yaml` | Enforces risk-based gates (exit `1` on gate failure) | Never overwrites approved cases; requires `--force` to replace | Yes |
| `holdout` | `evals/holdout.yaml` | Enforces risk-based gates (exit `1` on gate failure) | Never | No (protected against overfitting) |
| `fresh` | `evals/fresh.yaml` | Non-blocking exploratory run (exit `0` on routing failures) | Yes (default target when `frozen` already exists) | Yes (advisory findings) |

## 3. Trial Outcome (per-trial record inside a Harness Eval Run)

| Field | Type | Description |
|-------|------|-------------|
| `trial` | `int` | 1-indexed trial number (`1..N`) |
| `actual` | `str \| None` | Final scored route (trace-verified if available, else self-reported fallback) |
| `reported_route` | `str \| None` | Route parsed from `ROUTE:` text line |
| `trace_route` | `str \| None` | Route extracted from harness tool/skill/command trace |
| `detection_source` | `str` | `"trace"` or `"self-report"` or `"none"` |
| `observed_calls` | `list[str]` | Raw route IDs observed in the trace |
| `mismatch_flagged` | `bool` | `True` when `trace_route` and `reported_route` are both present and disagree |
| `violated_must_not` | `list[str]` | Forbidden routes invoked or reported during this trial |
| `passed` | `bool` | `True` iff `actual == expected`, `not violated_must_not`, and (for `type == "none"`) no route was triggered |
| `returncode` | `int \| None` | Subprocess exit code (`None` on `WorkflowError`/timeout) |
| `stdout` | `str` | Captured stdout |
| `stderr` | `str` | Captured stderr |

## 4. Aggregated Case Result (per-case summary inside a Harness Eval Run)

| Field | Type | Description |
|-------|------|-------------|
| `id`, `prompt`, `expected`, `route`, `type`, `critical`, `must_not` | — | Case contract fields |
| `trials` | `int` | Number of trials executed |
| `passed_count` | `int` | Trials where `passed` is `True` |
| `failed_count` | `int` | Trials where `passed` is `False` |
| `pass_rate` | `float` | `passed_count / trials` (0.0 to 1.0) |
| `required_threshold` | `float` | Critical threshold if `critical` else standard threshold (0.0 to 1.0) |
| `gate_passed` | `bool` | `pass_rate >= required_threshold` |
| `passed` | `bool` | Backward-compatible alias for `gate_passed` |
| `actual` | `str \| None` | Most common (or first) trial `actual` for backward-compatible display |
| `trial_results` | `list[TrialOutcome]` | Full per-trial details |
| `stdout`, `stderr`, `returncode` | — | Representative output (first failed trial if any, else first trial) for backward compatibility |

## 5. Harness Eval Run (`evals/results/<harness>.json`)

Format identifier: `"awd-builder-routing-eval-results"` (reads `version: 1` and writes `version: 2`).

Key fields:
- `version`: `2`
- `run_at`: UTC ISO-8601 timestamp
- `eval_set`: `"frozen" | "holdout" | "fresh"`
- `evals_file`: relative path to evaluated YAML file
- `evals_sha256`: SHA-256 digest of evaluated YAML file
- `eval_harness`: harness name
- `eval_model`: pinned model name (or `None`)
- `trials`: configured trials per case
- `thresholds`: `{"standard": float, "critical": float}`
- `summary`: `{total, passed, failed, total_trials, passed_trials, failed_trials, pass_rate, gate_passed, critical_failed, confidence_note}`
- `components`: canonical component snapshot (existing schema)
- `results`: `list[AggregatedCaseResult]`

## 6. Comparison Matrix (`evals/results/comparison.md` / JSON)

Derived on demand from saved `Harness Eval Run` files (`evals/results/*.json` + legacy `evals/results.json` if present):
- `columns`: list of `{harness, model, run_at, eval_set, trials, stale, stale_reasons}`
- `rows`: matrix keyed by `route` (and optionally per-case breakdown) containing `{pass_rate, passed_count, total_trials, gate_passed, detection_sources}` per column
- `overall`: summary row per harness × model with gate status and staleness indicator

## 7. State Transitions

```text
fresh (proposed) --[evals promote]--> frozen (approved)
frozen (approved) --[evals run --set frozen]--> evals/results/<harness>.json (gating)
holdout (approved) --[evals run --set holdout]--> evals/results/<harness>.holdout.json (gating, no analysis prompt leak)
fresh (proposed) --[evals run --set fresh]--> evals/results/<harness>.fresh.json (non-blocking findings)
```

For `evals/results/<harness>*.json`:
- `stale = False` when `components` snapshot matches current canonical files AND `evals_sha256` matches current eval set file.
- `stale = True` otherwise, with human-readable `stale_reasons`.
