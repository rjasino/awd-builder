---
description: "Task list for Phase D structural refactors"
---

# Tasks: Phase D Structural Refactors

**Input**: Design documents from `/specs/006-phase-d-structural-refactors/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/plan-file.md, quickstart.md

**Tests**: Required by the constitution (Principle II): each behavior change gets a test first. The test is written before the implementation and must fail without it.

**Format**: `- [ ] T### [P?] [Story?] Description with file path`. All paths are relative to the repository root.

**Story map**: US1 = shared component handling (D1), US2 = uniform plan interpretation (D3, D4), US3 = harness descriptors (D2), US4 = uniform errors and reporting (D5, D6).

> Checkpoint after every task group: `python -m unittest discover -s tests` and `ruff check` both pass, and golden outputs are unchanged.

## Phase 1: Setup

- [X] T001 Record the baseline: run `python -m unittest discover -s tests` and `ruff check`, and note the test count in `specs/006-phase-d-structural-refactors/quickstart.md` under a "Baseline" heading
- [X] T002 [P] Verify the unconfirmed backlog item `TOOLS[codex/antigravity]` legacy `.agents/*` dir usage in `src/awd_builder/core/constants.py` and record the finding in `specs/006-phase-d-structural-refactors/research.md` (R6)
- [X] T003 [P] Create a sync parity fixture helper in `tests/sync/parity.py` that runs sync on a temp fixture project for all harnesses and returns a `{relative path: bytes}` snapshot

---

## Phase 2: Foundational

**Purpose**: Characterization tests that lock current behavior before any refactor.

- [X] T004 [P] Add a characterization test in `tests/cli/test_error_handling.py` asserting that each command (`app`, `blueprint`, `scaffold`, `switch`, `sync`, `enhance`, `evals`) returns exit code 2 and prints `error: <message>` to stderr on a `WorkflowError`
- [X] T005 [P] Add a characterization test in `tests/plan/test_plan_kind.py` covering current app-plan and workflow-plan loading for `sync` and `switch`, including legacy `tool`/`integration` and `model` plans
- [X] T006 Confirm `tests/sync/test_golden_outputs.py` covers every harness in `core/constants.py` `HARNESS_NAMES`; add missing harness fixtures if not

**Checkpoint**: Baseline behavior is locked; user stories can start.

---

## Phase 3: User Story 4 - Uniform error and progress output (Priority: P2, done first because it is independent and low risk)

**Goal**: One error handler and one reporter. **Independent Test**: T004 passes with only `cli/main.py` catching `WorkflowError`, and the eval runner has no `redirect_stdout`.

### Tests

- [X] T007 [P] [US4] Add tests in `tests/core/test_report.py` for the Reporter (`info`, `warn` to stderr, `step`, quiet mode produces no output)
- [X] T008 [P] [US4] Extend `tests/cli/test_error_handling.py` with a test that a non-`WorkflowError` exception is not swallowed (it still raises with a traceback)

### Implementation

- [X] T009 [US4] Implement `Reporter` in `src/awd_builder/core/report.py` per data-model.md `Reporter`, and wrap or replace `print_step` in `src/awd_builder/core/terminal.py`
- [X] T010 [US4] Add a single `WorkflowError` handler in `src/awd_builder/cli/main.py` (stderr `error: <message>`, return 2)
- [X] T011 [US4] Audit each `except WorkflowError` in `src/awd_builder/cli/commands/app.py` (lines ~17, ~35), `blueprint.py` (~23), `scaffold.py` (~33, ~46, ~85, ~112); remove blocks that only print and return 2, and keep and document any that do cleanup
- [X] T012 [P] [US4] Audit and remove the remaining duplicate handlers in `src/awd_builder/scaffold/__init__.py`, `src/awd_builder/evals/workflows.py` and `src/awd_builder/scaffold/app.py` using the same rule as T011
- [X] T013 [US4] Replace `redirect_stdout` in `src/awd_builder/evals/runner.py` (~line 140) with a quiet Reporter passed through the call chain (`evals/workflows.py`, callees as needed)
- [X] T014 [US4] Migrate `print` calls to the Reporter in `src/awd_builder/sync/` and `src/awd_builder/scaffold/workflow.py` first, then the other `scaffold/*.py` and `evals/*.py`; keep the user-visible text identical

**Checkpoint**: US4 acceptance scenarios hold; no `redirect_stdout` in `src/`.

---

## Phase 4: User Story 1 - Single-source component handling (Priority: P1)

**Goal**: One `Component` type and loader. **Independent Test**: the parity snapshot from T003 is identical before and after, and sync and evals use the same loader.

### Tests

- [X] T015 [P] [US1] Add `tests/sync/test_components.py`: loader returns identical `Component` lists for agents/skills/commands, malformed front matter raises `WorkflowError`, duplicate names are rejected
- [X] T016 [P] [US1] Add a parity test in `tests/sync/test_components.py` asserting that `evals` and `sync` receive equal components for the same fixture

### Implementation

- [X] T017 [US1] Implement the `Component` frozen dataclass and `load_canonical_components(target)` in `src/awd_builder/sync/components.py`, with fields and rules per `data-model.md` `Component.kind`, `Component.name`, `Component.source`, `Component.routes`, `Component.frontmatter`
- [X] T018 [US1] Export the new API from `src/awd_builder/sync/__init__.py` (public names only)
- [X] T019 [US1] Migrate `src/awd_builder/sync/outputs.py` and `src/awd_builder/sync/engine.py` to the shared loader
- [X] T020 [P] [US1] Migrate `src/awd_builder/evals/components.py` to the shared loader
- [X] T021 [P] [US1] Migrate `src/awd_builder/sync/overrides.py` and `src/awd_builder/sync/enhance.py` to the shared loader
- [X] T022 [US1] Remove superseded per-call dict parsing (dead code per Constitution IV) and confirm the parity snapshot is unchanged

**Checkpoint**: US1 delivered. Together with US4 this is the suggested MVP.

---

## Phase 5: User Story 2 - Uniform plan interpretation (Priority: P1)

**Goal**: One normalized `Plan`, kind decided by content, `generator_model` support. **Independent Test**: a renamed plan file gives identical sync output, and conflicting model keys give a clear error (exit code 2).

### Tests

- [X] T023 [P] [US2] Add `tests/plan/test_plan_model.py`: kind by content (app and workflow, renamed file, empty file fallback by name), alias resolution (`agy` becomes `antigravity`), exclusions, legacy `tool`/`integration` mapping
- [X] T024 [P] [US2] Add tests in `tests/plan/test_plan_model.py` for `model` only, `generator_model` only, both equal, both differing (error), per `contracts/plan-file.md`
- [X] T025 [P] [US2] Add CLI tests in `tests/cli/test_cli.py` that `sync --plan custom.yaml` and `switch --plan custom.yaml` behave the same as the default plan file name

### Implementation

- [X] T026 [US2] Implement the `Plan` dataclass and `normalize_plan` in `src/awd_builder/plan/model.py` with fields and rules per `data-model.md` `Plan.kind`, `Plan.harnesses`, `Plan.exclusions`, `Plan.generator`, `Plan.generator_model`, `Plan.raw`; isolate legacy `tool`/`integration` handling in one function
- [X] T027 [US2] Make `load_plan` in `src/awd_builder/plan/loader.py` return or expose the normalized `Plan`, keeping the raw-dict API for callers not yet migrated
- [X] T028 [US2] Replace file-name plan selection in `src/awd_builder/cli/commands/sync.py` (~24), `src/awd_builder/cli/commands/switch.py` (~33) and `src/awd_builder/sync/__init__.py` (~33) with `Plan.kind`
- [X] T029 [US2] Migrate readers of `plan["model"]` (search `src/awd_builder/` for `["model"]` and `.get("model")`) to `Plan.generator_model`; leave `evals/report.py` and `evals/workflows.py`, which already emit `generator_model`
- [X] T030 [P] [US2] Make `plan/validation.py` and `plan/exclusions.py` accept `generator_model` as a valid key alongside `model` (keep the unsupported-key error for anything else)
- [X] T031 [US2] Document the accepted keys in `src/awd_builder/resources/templates/workflow-plan.template.yaml` comments only (no key renames) and confirm `tests/test_package_data.py` still passes

**Checkpoint**: US2 acceptance scenarios hold; plan kind is decided in one place.

---

## Phase 6: User Story 3 - Harness descriptors (Priority: P2)

**Goal**: One description per harness; derived tables. **Independent Test**: golden outputs unchanged for the migrated harness and its metadata is defined once.

### Tests

- [X] T032 [P] [US3] Add `tests/core/test_harnesses.py`: derived `AGENTS_DIR_HARNESSES`, `HARNESS_ALIASES`, `HARNESS_HINTS` equal the pre-refactor values (snapshot them as literals first), aliases are globally unique, an unmigrated harness falls back
- [X] T033 [P] [US3] Add a parity test in `tests/sync/test_golden_outputs.py` (or a new file) that runs sync for each migrated harness and compares it to the T003 snapshot

### Implementation

- [X] T034 [US3] Implement the `HarnessSpec` dataclass and registry in `src/awd_builder/core/harnesses.py` per `data-model.md` `HarnessSpec.name`, `HarnessSpec.aliases`, `HarnessSpec.uses_agents_dir`, `HarnessSpec.hint`, `HarnessSpec.speckit_key`, `HarnessSpec.capabilities`
- [X] T035 [US3] Derive `AGENTS_DIR_HARNESSES`, `HARNESS_ALIASES`, `HARNESS_NAMES`, `WORKFLOW_HARNESS_NAMES` and `HARNESS_CAPABILITIES` in `src/awd_builder/core/constants.py` from the registry (the names stay importable); update `src/awd_builder/sync/capabilities.py`
- [X] T036 [US3] Derive `HARNESS_HINTS` and the Spec Kit mapping from the registry (find them in `src/awd_builder/sync/` and `src/awd_builder/scaffold/`)
- [X] T037 [US3] Migrate `src/awd_builder/sync/outputs.py` to a writer lookup keyed by harness name, keeping the existing branch as a fallback for unmigrated harnesses; migrate `opencode` first
- [X] T038 [US3] Migrate `claude-code`, then `github-copilot`, `pi` and `cursor`, one per commit, running T033 after each
- [X] T039 [US3] Migrate `codex` and `antigravity`, applying the T002 finding about legacy `.agents/*` dirs
- [X] T040 [US3] Remove the fallback branch and any dead per-harness name chains once all harnesses are migrated (Constitution IV)

**Checkpoint**: US3 delivered; adding a harness is a one-description change.

---

## Phase 7: Polish & Cross-Cutting

- [X] T041 [P] Update the "Where to change things" section of `docs/architecture.md` to match the new layout (backlog E3)
- [X] T042 [P] Tick D1-D6 in `docs/improvement-opportunities.md` and mark D7 as deferred
- [X] T043 Run the full suite, `ruff check`, and the `quickstart.md` steps 1-7; confirm SC-001 to SC-006 from the spec
- [X] T044 [P] Add a changelog or release-note entry if the repository keeps one (check `README.md`), noting that `generator_model` is accepted

---

## Dependencies & Execution Order

- Phase 1, then Phase 2, then the stories. All stories depend on Phase 2.
- US4 (D5, D6) is independent; do it first, which matches the plan's delivery order (D5, D6, D1, D3, D4, D2).
- US1 is independent of US4, but benefits from the Reporter in `evals`.
- US2 depends on nothing in US1 except shared loaders in `sync/__init__.py` (T028 touches the same file as T018, so sequence them).
- US3 depends on T002 and T003, and should come after US1 because `sync/outputs.py` is touched by both (T019 and T037).
- Polish comes last.

## Parallel Examples

- Setup: T002 and T003. Foundational: T004 and T005.
- US4 tests: T007 and T008. US1 tests: T015 and T016; migrations T020 and T021 after T017.
- US2 tests: T023, T024 and T025 together.
- US3 tests: T032 and T033. Polish: T041, T042 and T044.

## Implementation Strategy

- **MVP**: Phases 1-2, then US4 and US1. These are the lowest-risk steps and unlock the rest.
- **Incremental**: US2, then US3, one harness per commit. Release after each story checkpoint.
- **Rule**: if a parity or golden test changes, stop and fix the refactor, not the test.
