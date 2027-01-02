# Bug Assessment: Allow setting the model for `evals run`

- **Slug**: eval-run-model
- **Created**: 2027-01-02
- **Source**: pasted text
- **Verdict**: valid (feature gap / missing CLI plumbing)
- **Severity**: medium

## Report (verbatim or summarized)

> Add to set model to use for eval run.

## Symptom

When running `awd-builder evals run --harness <harness>`, there is no way to specify which model the evaluated harness should use. `evals run` always passes `model=None` to `run_agent()`, so each harness CLI falls back to its own configured default model and saved results record `"model": null` (`harness default` in Markdown summaries).

Expected behavior: users should be able to pass a model at execution time (e.g., `--model <model>`) so routing and outcome/gate evals run against that model and saved results/comparisons record it accurately.

## Reproduction

1. Run `awd-builder evals run --help` — no `--model` option is listed.
2. Run `awd-builder evals run --harness <harness>` (e.g., `opencode`, `claude-code`, `codex`, `antigravity`).
3. Inspect the subprocess call or `evals/results/<harness>.json`: `--model` is never passed to the harness CLI, and `"model"` in the saved JSON is `null` (rendered as `harness default` in `evals/results/<harness>.md`).

## Suspected Code Paths

- `src/awd_builder/cli/commands/evals.py:68-150` — `run_parser` defines `--harness` / `--all-harnesses`, `--trials`, `--threshold`, etc., but does not define `--model`.
- `src/awd_builder/evals/runner.py:58-68` — `run_eval_harness(harness, prompt, target, timeout)` hardcodes `model=None` when calling `run_agent()`.
- `src/awd_builder/evals/runner.py:165-189` — `execute_routing_cases(...)` has no `model` parameter to forward to `run_eval_harness()`.
- `src/awd_builder/evals/workflows.py:216-234` — `_run_outcomes_suite(...)` does not pass `model` to `execute_outcome_cases(...)`.
- `src/awd_builder/evals/workflows.py:322-355` — `run(...)` calls `execute_routing_cases(...)` without `model` and hardcodes `eval_model=None` in `save_results(...)`.
- `src/awd_builder/evals/outcomes.py:153` — `_run_gate_case(...)` calls `run_agent(...)` without `model=`.
- `src/awd_builder/evals/outcomes.py:224-228` — `_run_outcome_case(...)` calls `run_agent(...)` without `model=`.
- `src/awd_builder/evals/outcomes.py:231-265` — `execute_outcome_cases(...)` has no `model` parameter to forward to `_run_gate_case()` / `_run_outcome_case()`.
- `src/awd_builder/core/process.py:64-135` — `run_agent()` **already supports** `model` and adds `["--model", model]` for `claude-code`, `codex`, `antigravity`, and `opencode`.
- `src/awd_builder/evals/report.py:150-241` — `save_results()` and `save_summary()` **already accept** `eval_model` and write `"model"` / `Eval model:`.
- `src/awd_builder/evals/compare.py:61-65` — `load_saved_runs()` **already keys** runs by `(harness, model)`.
- `tests/fixtures/help/awd-builder_evals_run.txt` — Golden help-text fixture for `awd-builder evals run --help`.

## Root Cause Hypothesis

The underlying execution, reporting, and comparison layers were already designed to accept an `eval_model` (`run_agent(..., model=...)`, `save_results(..., eval_model=...)`, `compare.py` keying by `(harness, model)`), but the CLI flag and intermediate plumbing in `cli/commands/evals.py`, `evals/workflows.py`, `evals/runner.py`, and `evals/outcomes.py` were never wired up and were left hardcoded to `None`. Confidence: **high**.

## Proposed Remediation

**Preferred**: Add an optional `--model` flag to `awd-builder evals run` and thread it through routing and outcome execution as well as result reporting:

1. Add `--model` (default `None`) to `run_parser` in `src/awd_builder/cli/commands/evals.py`.
2. Add optional `model=None` parameter to `run_eval_harness()` and `execute_routing_cases()` in `src/awd_builder/evals/runner.py`, forwarding `model=model` to `run_agent()`.
3. Add optional `model=None` parameter to `execute_outcome_cases()`, `_run_gate_case()`, and `_run_outcome_case()` in `src/awd_builder/evals/outcomes.py`, forwarding `model=model` to `run_agent()`.
4. In `src/awd_builder/evals/workflows.py`:
   - Read `model = getattr(args, "model", None)`.
   - Reject `--model` combined with multiple harnesses (`--all-harnesses` or repeated `--harness`), matching the existing guard on `--output`/`--summary`.
   - Pass `model=model` to `execute_routing_cases(...)` and `_run_outcomes_suite(...)`.
   - Pass `eval_model=model` to `save_results(...)` (instead of `None`) and record `model` in `save_outcome_report(...)`.
5. Update `tests/fixtures/help/awd-builder_evals_run.txt` (and `README.md` if documenting `evals run` flags).

**Alternatives**:
- *Support repeatable per-harness syntax (e.g., `--model harness=model`)* — more flexible for `--all-harnesses` runs, but adds parsing complexity and diverges from the existing single-flag `--model` convention used elsewhere.
- *Also support reading a default eval model from `workflow-plan.yaml` (e.g., `evals.model`)* — nice for repeatable CI pinning, but adds plan schema/validation changes beyond the immediate request.

**Files likely to change**:
- `src/awd_builder/cli/commands/evals.py`
- `src/awd_builder/evals/runner.py`
- `src/awd_builder/evals/outcomes.py`
- `src/awd_builder/evals/workflows.py`
- `tests/fixtures/help/awd-builder_evals_run.txt`
- `tests/evals/test_evals.py`
- `tests/evals/test_outcomes.py`

**Tests to add or update**:
- CLI help fixture test passes with the new `--model` flag.
- Routing `evals run --harness <h> --model <m>` passes `model="<m>"` to `run_agent()` and writes `"model": "<m>"` to the results JSON and `Eval model: \`<m>\`` to the Markdown summary.
- Omitting `--model` keeps passing `model=None` and recording `"model": null` (`harness default`).
- Outcome/gate `evals run --suite outcomes --harness <h> --model <m>` forwards `model="<m>"` to `run_agent()` for both approval gates and outcome cases.
- Multi-harness validation test (if `--model` is rejected with multiple harnesses).

## Risks & Considerations

- **Cross-harness model ID mismatch**: `opencode` expects `provider/model` (e.g., `anthropic/claude-sonnet-4`), whereas `claude-code` / `codex` / `antigravity` use their own model ID formats. Passing a single `--model` with `--all-harnesses` would likely fail on at least one harness unless guarded or explicitly noted.
- **No validation of model names against CLI**: Passing an invalid model name will fail at runtime inside the harness CLI subprocess (returning non-zero exit code / stderr), which is consistent with how `generator_model` already works for `claude-code`, `codex`, and `antigravity`.
- **Outcome results JSON**: `save_outcome_report()` in `src/awd_builder/evals/outcomes.py` does not currently include a `"model"` field; optionally recording it keeps outcome reports aligned with routing reports.
- **Backwards compatibility**: `--model` is optional and defaults to `None`, so existing commands, plans, and saved result files remain unaffected.

## Decisions / Resolved Questions

- **Multiple harnesses**: Reject `--model` when combined with multiple harnesses (`--all-harnesses` or repeated `--harness`), matching the existing `--output`/`--summary` guard.
- **Outcome reports**: Record the `model` field in `evals/results/<harness>.outcomes.json` when running `--suite outcomes` or `--suite all`.
