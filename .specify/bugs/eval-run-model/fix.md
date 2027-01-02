# Bug Fix: Allow setting the model for `evals run`

- **Slug**: eval-run-model
- **Fixed**: 2027-01-02
- **Assessment**: ./assessment.md
- **Status**: applied

## Summary

Added an optional `--model` CLI flag to `awd-builder evals run`, threaded it through routing and outcome/gate eval execution, rejected combining it with multiple harnesses, and recorded the model in both routing results/summaries and outcome reports.

## Changes

| File | Change | Notes |
|------|--------|-------|
| `src/awd_builder/cli/commands/evals.py` | modified | Added `--model` option (default `None`) to `evals run` |
| `src/awd_builder/evals/runner.py` | modified | Added `model=None` parameter to `run_eval_harness()` and `execute_routing_cases()`, forwarding `model=model` to `run_agent()` |
| `src/awd_builder/evals/outcomes.py` | modified | Added `model=None` parameter to `_run_gate_case()`, `_run_outcome_case()`, `execute_outcome_cases()`, and `save_outcome_report()`; forwarded `model=model` to `run_agent()` and recorded `"model"` in the outcomes JSON payload |
| `src/awd_builder/evals/workflows.py` | modified | Read `args.model`, rejected `--model` with multiple harnesses (`--all-harnesses` or repeated `--harness`), forwarded `model` to `execute_routing_cases()` and `_run_outcomes_suite()`, and passed `eval_model=model` to `save_results()` |
| `tests/fixtures/help/awd-builder_evals_run.txt` | modified | Regenerated help snapshot to include `--model MODEL` |
| `tests/evals/test_evals.py` | modified | Added tests verifying `--model` forwarding/recording in routing results & summary and rejection with multiple harnesses |
| `tests/evals/test_outcomes.py` | modified | Verified `model: null` by default and added test verifying `--model` forwarding and recording in outcomes JSON |

## Diff Highlights

- `src/awd_builder/evals/workflows.py`:
  ```python
  if len(harnesses) > 1 and model:
      raise WorkflowError(
          "--model cannot be combined with multiple harnesses; "
          "run each harness separately when specifying --model"
      )
  ```
- `src/awd_builder/evals/outcomes.py`:
  ```python
  payload = {
      "format": "awd-builder-outcome-eval-results",
      "version": 1,
      "model": model,
      ...
  }
  ```

## Tests Added or Updated

- `tests/evals/test_evals.py::EvalResultTests::test_run_forwards_model_and_records_in_results_and_summary` — verifies `model` is passed to `run_agent()`, recorded as `"model"` in `evals/results/<harness>.json`, and rendered as `Eval model: \`...\`` in `evals/results/<harness>.md`.
- `tests/evals/test_evals.py::EvalResultTests::test_run_rejects_model_with_multiple_harnesses` — verifies `WorkflowError` is raised when `--model` is combined with multiple `--harness` values.
- `tests/evals/test_outcomes.py::OutcomeEvalsTests::test_cli_evals_run_suite_outcomes` — asserts default `"model": None` in `outcomes.json`.
- `tests/evals/test_outcomes.py::OutcomeEvalsTests::test_cli_evals_run_suite_outcomes_records_and_forwards_model` — verifies `--model` is forwarded to `run_agent()` and recorded in `evals/results/<harness>.outcomes.json`.
- `tests/fixtures/help/awd-builder_evals_run.txt` — updated golden help snapshot for `awd-builder evals run --help`.

## Local Verification

- Commands run:
  - `python -m unittest tests.evals.test_evals tests.evals.test_outcomes` → `Ran 46 tests in 1.816s`, `OK (skipped=1)`
  - `python -m unittest tests.cli.test_help_snapshot` → `Ran 2 tests in 0.167s`, `OK`
- Manual checks: none (CLI help snapshot verified directly from `awd_builder.cli.main(['evals', 'run', '--help'])`).

## Deviations from Assessment

None. Implemented both resolved decisions from `assessment.md`: rejecting `--model` with multiple harnesses and recording `"model"` in outcome reports.

## Follow-ups

- Optionally document `--model` for `awd-builder evals run` in `README.md`.
