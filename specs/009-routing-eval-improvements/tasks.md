# Tasks: Routing Evaluation Process Improvements

**Input**: Design documents from `specs/009-routing-eval-improvements/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/cli-contract.md](contracts/cli-contract.md), [quickstart.md](quickstart.md)

**Tests**: Required by Constitution Principle II (Test-First Quality). Write hermetic `unittest` tests first in each phase and confirm they fail before implementing.

**Organization**: Tasks are grouped by user story (in priority order) so each story is independently testable.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: User story label (`[US1]`–`[US5]`) for traceability
- Every task includes exact repository-relative file paths and explicit `data-model.md` citations for constrained fields

---

## Phase 1: Foundational (Shared Constants & Set Helpers)

**Purpose**: Shared constants and path resolution helpers required across all user stories.

- [X] T001 Add eval set names (`frozen`, `holdout`, `fresh`), default eval set file paths (`evals/routing.yaml`, `evals/holdout.yaml`, `evals/fresh.yaml`), `DEFAULT_RESULTS_DIR` (`evals/results`), routing case enums (`positive`, `paraphrase`, `near-miss`, `none`; `approved`, `proposed`), and default thresholds (`90.0`, `100.0`) to `src/awd_builder/core/constants.py` (per `data-model.md` `Eval Set`, `Routing Case.type`, `Routing Case.status`, and `Harness Eval Run.thresholds`).
- [X] T002 Add pure path resolution helpers (`resolve_eval_set_path`, `default_harness_results_path`, `default_harness_summary_path`, `default_harness_outcomes_path`, `default_comparison_path`) to `src/awd_builder/evals/report.py` matching `contracts/cli-contract.md` default paths.

**Checkpoint**: Shared constants and per-harness/per-set path helpers are ready.

---

## Phase 2: User Story 1 - Preserve Per-Harness Results & Compare Matrix (Priority: P1) 🎯 MVP

**Goal**: Running `evals run --harness <name>` saves results independently per harness without overwriting sibling harness results, supports repeatable `--harness` / `--all-harnesses` and `--harness` on `diagnose`, and adds `evals compare` to render a route × harness × model matrix with staleness flags.

**Independent Test**: Run `evals run` sequentially for two harnesses (mocked agent runner), confirm both `evals/results/<harness>.json` and `.md` persist intact, and verify `evals compare` renders both columns and flags `[STALE]` after a canonical file edit.

### Tests for User Story 1

- [X] T003 [P] [US1] Create hermetic tests for comparison matrix aggregation, route × harness × model columns, staleness detection (`components` drift and `evals_sha256` mismatch), legacy `evals/results.json` (`version: 1`) loading, and JSON/Markdown output in `tests/evals/test_compare.py`.
- [X] T004 [P] [US1] Add tests in `tests/evals/test_evals.py` covering independent per-harness default output paths, sequential runs preserving prior harness results, repeatable `--harness` and `--all-harnesses`, rejection of custom `--output`/`--summary` with multiple harnesses, and `evals diagnose --harness <name>`.

### Implementation for User Story 1

- [X] T005 [US1] Create `src/awd_builder/evals/compare.py` implementing `load_saved_runs`, `build_comparison_matrix`, `format_comparison_markdown`, and `write_comparison_report` producing `data-model.md` `Comparison Matrix` (`columns`, `rows`, `overall`, `stale`, `stale_reasons`) and supporting both `version: 1` and `version: 2` result payloads.
- [X] T006 [US1] Update `src/awd_builder/evals/workflows.py` so `run()` defaults to per-harness output/summary/outcome paths, accepts multiple harnesses (writing `evals/results/comparison.md` when more than one harness runs), rejects ambiguous `--output`/`--summary` for multi-harness runs, and `diagnose()` resolves `--harness` to the corresponding per-harness result files while keeping legacy `evals/results.json` fallback.
- [X] T007 [US1] Add `compare(args)` workflow entry point in `src/awd_builder/evals/workflows.py` and export `compare` from `src/awd_builder/evals/__init__.py`.
- [X] T008 [US1] Update `src/awd_builder/cli/commands/evals.py` to make `--harness` repeatable (`action="append"`), add `--all-harnesses` on `evals run`, add `--harness` on `evals diagnose`, and register the `evals compare` subcommand (`--plan`, `--set`, `--evals`, `--results-dir`, `--output`, `--json`).

**Checkpoint**: User Story 1 is independently functional and delivers the MVP (per-harness storage + comparison matrix).

---

## Phase 3: User Story 2 - Multi-Trial Execution & Risk-Based Pass-Rate Gates (Priority: P1)

**Goal**: Run each routing case for `--trials N` isolated trials, compute pass rates per case/route/overall, enforce `--critical-threshold` (default 100%) and `--threshold` (default 90%) gates, and include rule-of-three sample-size confidence notes in reports.

**Independent Test**: Run a fixture suite with `--trials 3` where a standard case passes 2/3 and a critical case passes 2/3; confirm `trial_results` records all 3 trials per case, `pass_rate` is `2/3`, critical gate fails with exit code `1`, and the summary includes the rule-of-three confidence note.

### Tests for User Story 2

- [X] T009 [P] [US2] Add tests in `tests/evals/test_evals.py` covering `--trials 3` execution counts, per-case `pass_rate` and `trial_results`, timeout/error isolation per trial, critical case failing gate on 1/3 failures, standard case passing/failing `--threshold`, invalid `--trials`/`--threshold`/`--critical-threshold` rejection, and rule-of-three confidence note rendering.

### Implementation for User Story 2

- [X] T010 [US2] Update `src/awd_builder/evals/runner.py` to execute each case for `trials` independent iterations, aggregate `data-model.md` `Aggregated Case Result` (`trials`, `passed_count`, `failed_count`, `pass_rate`, `required_threshold`, `gate_passed`, `passed`, `actual`, `trial_results`, `stdout`, `stderr`, `returncode`), and isolate subprocess/timeout errors to the individual trial.
- [X] T011 [US2] Update `src/awd_builder/evals/report.py` to emit `version: 2` `data-model.md` `Harness Eval Run` (`trials`, `thresholds`, `summary.total_trials`, `summary.passed_trials`, `summary.failed_trials`, `summary.pass_rate`, `summary.gate_passed`, `summary.critical_failed`, `summary.confidence_note`) and render pass counts, pass rates, gate status, and rule-of-three confidence notes in Markdown summaries.
- [X] T012 [US2] Wire and validate `--trials` (`>= 1`), `--threshold` (`0..100`), and `--critical-threshold` (`0..100`) in `src/awd_builder/cli/commands/evals.py` and `src/awd_builder/evals/workflows.py`, failing with `WorkflowError` on invalid values and returning exit code `1` on gate failure.

**Checkpoint**: Multi-trial execution and risk-based pass-rate gating work independently and integrate with per-harness comparison.

---

## Phase 4: User Story 3 - Frozen Case Contract & Non-Destructive Generation (Priority: P2)

**Goal**: Support enriched routing case fields (`route`, `type`, `critical`, `expect`/`expected`, `must_not`, `status`) with full backward compatibility, enforce `must_not` and `type: none` rules during scoring, and make `evals init` preserve approved frozen cases by default.

**Independent Test**: Load a legacy `evals/routing.yaml` and an enriched `evals/routing.yaml`; verify `must_not` violations fail the trial, `type: none` rejects triggered routes, and `evals init` without `--force` does not overwrite approved cases.

### Tests for User Story 3

- [X] T013 [P] [US3] Add tests in `tests/evals/test_evals.py` covering enriched `Routing Case` validation (valid/invalid `type`, `critical`, `expect` vs `expected` conflict, `must_not` overlapping `expected`, `status`), legacy file compatibility, `must_not` violation scoring, `type: none` scoring, and non-destructive `evals init` (`--set fresh` default when frozen exists, `--append` adding `status: proposed`).

### Implementation for User Story 3

- [X] T014 [US3] Extend `load_cases()` and add `append_proposed_cases()` in `src/awd_builder/evals/cases.py` enforcing every constrained field from `data-model.md` `Routing Case` (`id`, `prompt`, `expected`/`expect`, `route`, `type`, `critical`, `must_not`, `status`).
- [X] T015 [US3] Update trial scoring in `src/awd_builder/evals/runner.py` to populate `data-model.md` `Trial Outcome.violated_must_not` and fail trials when any `must_not` route is selected or when a `type: none` case triggers any workflow route.
- [X] T016 [US3] Update `init()` in `src/awd_builder/evals/workflows.py` and flags (`--set {frozen,fresh}`, `--append`) in `src/awd_builder/cli/commands/evals.py` so existing approved cases in `evals/routing.yaml` are never overwritten unless `--force` is passed (defaulting to `fresh` proposal output or appending `status: proposed` cases with `--append`), and never reading `evals/holdout.yaml`.

**Checkpoint**: Approved frozen cases are protected and contract metadata is validated and enforced.

---

## Phase 5: User Story 4 - Separate Frozen, Holdout, and Fresh Sets & Promote (Priority: P2)

**Goal**: Support `--set {frozen,holdout,fresh}` across eval commands, keep `fresh` runs non-blocking (exit code `0`), protect `holdout` from generation and failure-analysis prompts, and add `evals promote` to move reviewed cases from `fresh` into `frozen`.

**Independent Test**: Run `evals run --set fresh` with failing cases and confirm exit code `0`; promote a case with `evals promote` and verify it lands in `evals/routing.yaml` with `status: approved` (rejecting duplicate IDs); run `evals run --set holdout` and confirm no failure-analysis call runs.

### Tests for User Story 4

- [X] T017 [P] [US4] Add tests in `tests/evals/test_evals.py` covering `--set fresh` non-blocking exit code `0`, `--set holdout` gating exit code `1` with failure-analysis suppression, `evals diagnose` refusing automatic analysis on `holdout`, and `evals promote` (`--dry-run`, happy path, missing ID, duplicate ID conflict).

### Implementation for User Story 4

- [X] T018 [US4] Implement `promote_cases()` in `src/awd_builder/evals/cases.py` that moves requested IDs from `--from` (default `evals/fresh.yaml`) to `--to` (default `evals/routing.yaml`) with `status: approved` (per `data-model.md` `Routing Case.status`), refusing missing source IDs and duplicate target IDs with `WorkflowError`.
- [X] T019 [US4] Update `run()` and `diagnose()` in `src/awd_builder/evals/workflows.py` to support `--set {frozen,holdout,fresh}` routing (defaulting to set-specific output/summary paths per `contracts/cli-contract.md`), return exit code `0` for exploratory `fresh` routing failures, and skip/block failure-analysis prompt generation on `holdout`.
- [X] T020 [US4] Add `promote(args)` in `src/awd_builder/evals/workflows.py`, export `promote` from `src/awd_builder/evals/__init__.py`, and register `--set` on `evals run`/`evals diagnose` plus the `evals promote` subcommand (`ids`, `--from`, `--to`, `--dry-run`) in `src/awd_builder/cli/commands/evals.py`.

**Checkpoint**: `frozen`, `holdout`, and `fresh` sets work end-to-end with safe promotion.

---

## Phase 6: User Story 5 - Trace-Based Route Detection Adapters (Priority: P3)

**Goal**: Prefer observed tool/skill/command calls from harness execution traces over model self-reported prose using a data-driven per-harness adapter registry, recording `detection_source`, `observed_calls`, and `mismatch_flagged`.

**Independent Test**: Run `tests/evals/test_traces.py` with simulated trace payloads where prose claims route A while the trace invokes route B; confirm `actual` is route B, `detection_source` is `"trace"`, and `mismatch_flagged` is `True`, and confirm plain-text output falls back to `"self-report"`.

### Tests for User Story 5

- [X] T021 [P] [US5] Create `tests/evals/test_traces.py` testing trace extraction for `opencode`, `claude-code`, `codex`, and `antigravity`, fallback to `"self-report"` on plain-text output, `"none"` when neither trace nor `ROUTE:` line exists, and `mismatch_flagged` when trace disagrees with prose.

### Implementation for User Story 5

- [X] T022 [US5] Create `src/awd_builder/evals/traces.py` implementing a data-driven `TRACE_ADAPTERS` registry and `detect_route_from_output(harness, stdout, fallback_aliases)` returning `(actual, reported_route, trace_route, detection_source, observed_calls, mismatch_flagged)` per `data-model.md` `Trial Outcome`.
- [X] T023 [US5] Integrate `detect_route_from_output` into `src/awd_builder/evals/runner.py`, record trace metadata in `Trial Outcome`, and surface `detection_source` and mismatch warnings in `src/awd_builder/evals/report.py` and `src/awd_builder/evals/compare.py`.

**Checkpoint**: Trace-verified scoring works across all supported eval harnesses with clean self-report fallback.

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: Update CLI help snapshots, documentation, and verify everything end-to-end.

- [X] T024 [P] Update CLI help snapshot fixtures (if present under `tests/fixtures/help/`) and verify `tests/cli/test_help_snapshot.py` passes with the new `evals` flags and subcommands.
- [X] T025 [P] Update `README.md` and `docs/architecture.md` to document per-harness result paths, `evals compare`, `--trials`/thresholds, enriched frozen cases, `frozen`/`holdout`/`fresh` sets, `evals promote`, and trace-based detection.
- [X] T026 Run full validation suite (`python -m unittest discover -s tests` and `ruff check src tests`) and fix any regressions or lint issues.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 (Foundational)**: Starts immediately; blocks all user story phases.
- **Phase 2 (US1 — MVP)**: Depends on Phase 1. Independently testable and shippable.
- **Phase 3 (US2 — Multi-Trial)**: Depends on Phase 1; integrates cleanly with Phase 2 result files.
- **Phase 4 (US3 — Frozen Cases)**: Depends on Phase 1; updates `cases.py` and `runner.py` scoring.
- **Phase 5 (US4 — Sets & Promote)**: Depends on Phase 4 (reuses `status` and `cases.py` helpers).
- **Phase 6 (US5 — Traces)**: Depends on Phase 1; integrates into `runner.py`, `report.py`, and `compare.py`.
- **Phase 7 (Polish)**: Depends on completion of all desired user stories.

### Parallel Opportunities

- Within every story, test tasks marked `[P]` run before or in parallel with independent module tasks.
- In Phase 2: `T003` and `T004` run in parallel.
- In Phase 7: `T024` and `T025` run in parallel.

### Suggested MVP Scope

- **Phase 1 + Phase 2 (US1)** immediately resolves the multi-harness overwrite problem and adds `evals compare` with staleness indicators.
- Follow with **Phase 3 (US2)** for multi-trial pass-rate gating, then **Phases 4–5 (US3–US4)** for frozen/holdout/fresh workflows, and **Phase 6 (US5)** for trace-based detection.
