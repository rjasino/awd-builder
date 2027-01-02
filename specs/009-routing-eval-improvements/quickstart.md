# Quickstart Validation Guide: Routing Evaluation Process Improvements

**Feature**: `009-routing-eval-improvements` | **Date**: 2027-01-02

This guide validates the implemented feature end-to-end against [spec.md](spec.md), [data-model.md](data-model.md), and [cli-contract.md](contracts/cli-contract.md).

## Prerequisites

- Python virtual environment activated (`.venv/`).
- Existing test suite passes: `python -m unittest discover -s tests`.
- Sample workflow project directory containing `workflow-plan.yaml` with at least two harnesses configured (e.g., `opencode` and `claude-code`).

## Scenario 1: Per-Harness Results & Comparison Matrix (US1)

1. Run routing evals for the first harness only:
   ```bash
   awd-builder evals run . --harness opencode
   ```
   **Expect**: `evals/results/opencode.json` and `evals/results/opencode.md` are created.
2. Run routing evals for a second harness independently:
   ```bash
   awd-builder evals run . --harness claude-code
   ```
   **Expect**: `evals/results/claude-code.json` and `evals/results/claude-code.md` are created; `opencode.json` and `opencode.md` remain unchanged.
3. Generate the comparison matrix without re-running agents:
   ```bash
   awd-builder evals compare .
   ```
   **Expect**: Displays a route × harness × model table containing both `opencode` and `claude-code` with timestamps, pass rates, and staleness status.
4. Edit a canonical skill file and re-run `awd-builder evals compare .`:
   **Expect**: Both columns show `[STALE]` indicating component drift.

## Scenario 2: Multi-Trial Pass-Rate Gates (US2)

1. Run a suite containing at least one `critical: true` case with multiple trials:
   ```bash
   awd-builder evals run . --harness opencode --trials 3 --threshold 90 --critical-threshold 100
   ```
   **Expect**: Each case executes 3 isolated trials; report lists pass counts, pass rates, gate results, and a small-sample confidence note.
2. Confirm a single failed trial on a `critical: true` case exits with code `1`.

## Scenario 3: Frozen Cases & Non-Destructive Generation (US3)

1. Verify an existing legacy `evals/routing.yaml` (with only `id`, `prompt`, `expected`) still loads and runs cleanly.
2. Run `awd-builder evals init . --set fresh` (or `--append` on `frozen`):
   **Expect**: Existing approved cases in `evals/routing.yaml` remain byte-for-byte untouched; proposed cases are written separately or appended with `status: proposed`.

## Scenario 4: Separate Frozen, Holdout, and Fresh Sets (US4)

1. Run the exploratory set:
   ```bash
   awd-builder evals run . --harness opencode --set fresh
   ```
   **Expect**: Any failures are reported as findings and saved to `evals/results/opencode.fresh.json`, while the command exits `0`.
2. Promote a valid case from `fresh` into `frozen`:
   ```bash
   awd-builder evals promote . <case-id> --dry-run
   awd-builder evals promote . <case-id>
   ```
   **Expect**: `<case-id>` is added to `evals/routing.yaml` with `status: approved` without overwriting existing cases.
3. Run the holdout set:
   ```bash
   awd-builder evals run . --harness opencode --set holdout
   ```
   **Expect**: Results save to `evals/results/opencode.holdout.json`, gates are enforced, and no failure-analysis prompt runs against holdout cases.

## Scenario 5: Trace-Based Route Detection (US5)

- Validated via hermetic unit tests using simulated harness outputs where prose claims one route and trace tool/skill calls invoke another:
  - `actual` resolves to the trace-observed route.
  - `detection_source` is recorded as `"trace"`.
  - `mismatch_flagged` is `True`.
  - Plain-text outputs fall back to `detection_source: "self-report"`.

## Automated Verification

```bash
python -m unittest discover -s tests
ruff check src tests
```
