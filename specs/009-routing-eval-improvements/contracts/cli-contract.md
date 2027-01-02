# CLI Contract: Routing Evaluation Commands

**Feature**: `009-routing-eval-improvements` | **Date**: 2027-01-02

## `awd-builder evals init [path]`

Generates routing eval cases without destroying approved frozen cases.

- Existing flags retained: `--plan`, `--force`, `--timeout`, `--dry-run`.
- New flags:
  - `--set {frozen,fresh}` (optional; default: `frozen` if `evals/routing.yaml` does not exist, otherwise `fresh` so approved frozen cases are never overwritten).
  - `--append` (flag): when targeting `frozen` and the file exists, append new unique proposed cases with `status: proposed` instead of failing or overwriting approved cases.
- Behavior:
  - If `evals/routing.yaml` exists and neither `--force`, `--append`, nor `--set fresh` is provided, fail with a `WorkflowError` instructing the user to use `--set fresh`, `--append`, or `--force`.
  - Never reads or modifies `evals/holdout.yaml`.
- Exit codes: `0` on success, non-zero on error.

## `awd-builder evals run [path]`

Runs routing (and/or outcome) evals against one or more harnesses with optional multi-trial pass-rate gating.

- Existing flags retained: `--plan`, `--evals`, `--suite {routing,outcomes,all}`, `--outcomes`, `--only ID`, `--timeout`, `--output`, `--summary`, `--no-analysis`, `--dry-run`.
- Updated/new flags:
  - `--harness NAME`: repeatable (`action="append"`). Required unless `--all-harnesses` is passed.
  - `--all-harnesses`: evaluate every configured harness in `workflow-plan.yaml` that supports eval execution.
  - `--set {frozen,holdout,fresh}` (default: `frozen`): selects the eval set path unless `--evals` is explicitly overridden.
  - `--trials N` (default: `1`): independent clean trials per case (`N >= 1`).
  - `--threshold PCT` (default: `90.0`): pass-rate threshold (0–100) for standard (non-critical) cases.
  - `--critical-threshold PCT` (default: `100.0`): pass-rate threshold (0–100) for `critical: true` cases.
- Default output paths (when `--output` / `--summary` are omitted):
  - `frozen`: `evals/results/<harness>.json`, `evals/results/<harness>.md`
  - `holdout`: `evals/results/<harness>.holdout.json`, `evals/results/<harness>.holdout.md`
  - `fresh`: `evals/results/<harness>.fresh.json`, `evals/results/<harness>.fresh.md`
  - Outcomes: `evals/results/<harness>.outcomes.json`
  - When multiple harnesses are run in one invocation, also writes `evals/results/comparison.md`.
- Gating & exit codes:
  - `--set frozen` / `--set holdout`: returns `1` if any case fails its risk-based gate (or any outcome case fails for `outcomes`/`all`), else `0`.
  - `--set fresh`: prints findings and saves report; returns `0` even if exploratory routing cases fail.
  - Custom `--output`/`--summary` are rejected when multiple harnesses are requested (ambiguous target) with an actionable error.
  - Failure analysis is skipped for `--set holdout` to prevent overfitting tuning prompts on holdout cases.

## `awd-builder evals diagnose [path]`

Analyzes failed cases from a saved routing eval run.

- Existing flags retained: `--plan`, `--evals`, `--results`, `--summary`, `--timeout`.
- New flag:
  - `--harness NAME`: resolves default `--results` to `evals/results/<harness>.json` and `--summary` to `evals/results/<harness>.md` (unless explicitly overridden).
  - `--set {frozen,fresh}` (default: `frozen`): selects the corresponding per-harness result file when `--harness` is used. Refuses `holdout` unless overridden? Wait: keep it clear — refuses automatic failure-analysis prompt generation on `holdout` so holdout stays protected.
- Backward compatibility: when `--harness` is omitted and `--results` is omitted, checks `evals/results.json` as before.

## `awd-builder evals compare [path]`

Reads saved per-harness result files and outputs a unified **route × harness × model** comparison matrix.

- Flags:
  - `--plan` (default: `workflow-plan.yaml`)
  - `--set {frozen,holdout,fresh}` (default: `frozen`)
  - `--evals` (optional override for staleness digest comparison)
  - `--results-dir` (default: `evals/results`)
  - `--output` (optional Markdown output path, e.g., `evals/results/comparison.md`)
  - `--json` (optional JSON output to stdout)
- Output:
  - Shows each evaluated harness × model column with pass rate per route, overall gate status, trial count, timestamp, detection source breakdown (`trace` vs `self-report`), and `[STALE]` indicator when canonical components or eval file changed since that run.
- Exit codes: `0` when comparison renders successfully (even if some harnesses are stale or failing); non-zero if no result files exist or input is invalid.

## `awd-builder evals promote [path] <id>...`

Promotes selected reviewed cases from `evals/fresh.yaml` into `evals/routing.yaml`.

- Flags:
  - `--from` (default: `evals/fresh.yaml`)
  - `--to` (default: `evals/routing.yaml`)
  - `--dry-run`: preview promoted cases without modifying files.
- Behavior:
  - Appends promoted cases with `status: approved` to the target file without altering any existing approved cases.
  - Fails with `WorkflowError` if a requested ID does not exist in `--from` or already exists in `--to`.
  - Exit codes: `0` on success, non-zero on error.
