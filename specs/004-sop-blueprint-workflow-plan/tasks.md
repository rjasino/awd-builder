# Tasks: Separate SOP Blueprint from Workflow Plan

**Input**: Design documents from `/specs/004-sop-blueprint-workflow-plan/`
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/cli-contracts.md, quickstart.md

**Tests**: Included per repository Constitution Principle II (Test-First Quality — hermetic `unittest` coverage written before or alongside implementation).

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3, US4, US5)
- Include exact file paths in descriptions

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Verify baseline test suite before making changes

- [X] T001 Verify existing test suite baseline passes via `.venv\Scripts\python.exe -m unittest discover -s tests -t .`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Split blueprint and workflow-plan loading and validation so all user stories build on strict layer boundaries

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [X] T002 [P] Add failing unit tests for `validate_blueprint()` (requiring `SOP Blueprint.sop` per `data-model.md`, forbidding `agents`/`skills`/`commands`/`scripts`/`gates` and `sop.steps[].mapping`) and `validate_plan()` (supporting `Workflow Plan.blueprint` and `sop_steps` without requiring `sop`) in `tests/plan/test_sop_validation.py`
- [X] T003 [P] Add failing unit tests for `resolve_plan_file()` defaulting to `workflow-plan.yaml` even when `blueprint.yaml` exists, plus `resolve_blueprint_file()` and `load_blueprint()` in `tests/plan/test_blueprint_sources.py`
- [X] T004 Split `validate_blueprint()` from `validate_plan()` in `src/awd_builder/plan/validation.py` enforcing `data-model.md` constraints (`SOP Blueprint.sop`, `SOP Blueprint.sop.clarifications`, `SOP Blueprint.sop.blueprint_approved`, `SOP Blueprint.sop.open_questions`, forbidding `agents`/`skills`/`commands`/`scripts`/`gates` and `sop.steps[].mapping`, and validating `Workflow Plan.blueprint` and `sop_steps` provenance)
- [X] T005 Update `resolve_plan_file()` to default to `workflow-plan.yaml` and add `resolve_blueprint_file()` and `load_blueprint()` in `src/awd_builder/plan/loader.py` (depends on T004)

**Checkpoint**: Foundation ready — `blueprint.yaml` and `workflow-plan.yaml` have separate loaders and validators.

---

## Phase 3: User Story 1 - Extract Domain-Only SOP Blueprint Without Component Implementation (Priority: P1) 🎯 MVP

**Goal**: `awd-builder scaffold interview` with SOP sources writes a domain-only `blueprint.yaml` (no `agents`/`skills`/`commands`/`scripts`/`gates`), stores clarifications in `sop.clarifications`, and leaves Layer 1 SOP files strictly read-only.

**Independent Test**: Run `scaffold interview` against a sample SOP file, answer an open question during review, and verify `blueprint.yaml` contains only SOP domain fields and `sop.clarifications`, has no component sections, and leaves the SOP file byte-for-byte unchanged.

### Tests for User Story 1

- [X] T006 [P] [US1] Update/add failing tests for SOP-driven `run_interview()` writing `blueprint.yaml` without `agents`/`skills`/`commands`/`scripts`/`gates` or `sop.steps[].mapping` in `tests/scaffold/test_sop_interview.py`
- [X] T007 [P] [US1] Update/add failing tests ensuring Layer 1 SOP files remain read-only and answered `open_questions` are stored in `SOP Blueprint.sop.clarifications` in `tests/scaffold/test_clarification_writeback.py`
- [X] T008 [P] [US1] Add failing CLI tests for `awd-builder scaffold interview` defaulting to `blueprint.yaml` and handling deprecated `--blueprint` flag as a no-op with warning in `tests/cli/test_scaffold_sop.py`

### Implementation for User Story 1

- [X] T009 [P] [US1] Update `build_sop_blueprint_prompt()` to generate SOP-only `blueprint.yaml` (removing top-level `agents`/`skills`/`commands`/`scripts`/`gates` and `sop.steps[].mapping`) in `src/awd_builder/scaffold/prompts.py`
- [X] T010 [P] [US1] Disable Layer 1 SOP file writeback in `persist_clarifications()` so external SOP files remain strictly read-only in `src/awd_builder/scaffold/sop_ingest.py`
- [X] T011 [US1] Update `run_interview()` and `review_blueprint()` to default output to `blueprint.yaml`, store answered questions in `SOP Blueprint.sop.clarifications` per `data-model.md`, and validate with `validate_blueprint()` in `src/awd_builder/scaffold/interview.py` (depends on T004, T009, T010)
- [X] T012 [US1] Update `run_interview_cmd()`, `--blueprint` (deprecated no-op with stderr warning), and next-step guidance (`awd-builder scaffold init`) in `src/awd_builder/cli/commands/scaffold.py` (depends on T011)

**Checkpoint**: User Story 1 is functional and independently testable.

---

## Phase 4: User Story 2 - Synthesize Workflow Plan from Approved Blueprint (Priority: P1)

**Goal**: `awd-builder scaffold init` detects `blueprint.yaml` (or `--from-blueprint`), verifies approval and resolved open questions, and synthesizes `workflow-plan.yaml` with `agents`/`skills`/`commands` (and `blueprint` + `sop_steps` provenance, omitting `sop:`), while preserving `--template` fallback when no blueprint exists.

**Independent Test**: Provide an approved `blueprint.yaml`, run `awd-builder scaffold init` (including `--dry-run` and `--force`), and verify `workflow-plan.yaml` is generated with components and provenance; also verify `--template` fallback in a workspace without `blueprint.yaml`.

### Tests for User Story 2

- [X] T013 [P] [US2] Add failing unit tests for `build_workflow_plan_from_blueprint_prompt()` and `synthesize_workflow_plan()` (verifying `Workflow Plan.blueprint`, `sop_steps` provenance, and omitted `sop:` section) in `tests/scaffold/test_sop_generation.py`
- [X] T014 [P] [US2] Add failing CLI tests for `awd-builder scaffold init` with `blueprint.yaml` (`--from-blueprint`, `--approve`, `--dry-run`, `--force`, unapproved/open-questions rejection) and `--template` fallback when `blueprint.yaml` is absent in `tests/cli/test_scaffold_sop.py`

### Implementation for User Story 2

- [X] T015 [US2] Add `build_workflow_plan_from_blueprint_prompt()` to synthesize `workflow-plan.yaml` (`agents`, `skills`, `commands`, optional `scripts`/`gates`, `Workflow Plan.blueprint`, `sop_steps`; omitting `sop:`) from `blueprint.yaml` in `src/awd_builder/scaffold/prompts.py`
- [X] T016 [US2] Implement `synthesize_workflow_plan()` verifying `SOP Blueprint.sop.blueprint_approved` and empty `SOP Blueprint.sop.open_questions` per `data-model.md`, supporting `--dry-run`, `--force`, and `--approve`, and validating output with `validate_plan()` in `src/awd_builder/scaffold/interview.py` (depends on T004, T015)
- [X] T017 [US2] Update `run_init()` and `register()` in `src/awd_builder/cli/commands/scaffold.py` to detect `blueprint.yaml` (or `--from-blueprint`), add `--from-blueprint`, `--approve`, and `--dry-run` flags, preserve `--template` fallback when no blueprint exists, and print next-step guidance (`awd-builder scaffold run`) (depends on T016)

**Checkpoint**: User Stories 1 and 2 form the complete `interview` → `init` pipeline.

---

## Phase 5: User Story 3 - Generate, Evaluate, and Sync Exclusively from Workflow Plan (Priority: P2)

**Goal**: `awd-builder scaffold run`, `sync`, `switch`, and `evals` resolve and validate `workflow-plan.yaml` by default even when `blueprint.yaml` is present, and guide the user to run `scaffold init` if `workflow-plan.yaml` is missing.

**Independent Test**: In a workspace with both `blueprint.yaml` and `workflow-plan.yaml`, run `scaffold run`, `sync`, `switch`, and `evals` and confirm they read `workflow-plan.yaml`; in a workspace with only `blueprint.yaml`, confirm `scaffold run` fails with guidance to run `scaffold init`.

### Tests for User Story 3

- [X] T018 [P] [US3] Add failing CLI tests verifying `scaffold run`, `sync`, `switch`, and `evals` read `workflow-plan.yaml` when both `blueprint.yaml` and `workflow-plan.yaml` exist, and error cleanly when only `blueprint.yaml` exists in `tests/cli/test_scaffold_sop.py`

### Implementation for User Story 3

- [X] T019 [US3] Add actionable `WorkflowError` when `workflow-plan.yaml` is missing while `blueprint.yaml` exists (directing user to run `awd-builder scaffold init`) in `src/awd_builder/plan/loader.py` (depends on T005)

**Checkpoint**: Downstream commands consistently target `workflow-plan.yaml`.

---

## Phase 6: User Story 4 - Keep Blueprint Synchronized with Read-Only SOP Sources (Priority: P2)

**Goal**: `awd-builder blueprint sync` targets `blueprint.yaml` explicitly, detects SOP source drift via SHA-256 hashes, and reconciles only `SOP Blueprint.sop` without modifying SOP files or `workflow-plan.yaml`.

**Independent Test**: Modify a tracked SOP file, run `awd-builder blueprint sync`, and verify `blueprint.yaml` updates its `sop:` section and source hashes while the SOP file and `workflow-plan.yaml` remain unchanged.

### Tests for User Story 4

- [X] T020 [P] [US4] Update failing tests for `sync_blueprint()` targeting `blueprint.yaml` explicitly, updating only `SOP Blueprint.sop`, and leaving `workflow-plan.yaml` and SOP files untouched in `tests/scaffold/test_blueprint_sync.py`
- [X] T021 [P] [US4] Update failing CLI tests for `awd-builder blueprint sync` targeting `blueprint.yaml` in `tests/cli/test_blueprint_cli.py`

### Implementation for User Story 4

- [X] T022 [US4] Update `build_blueprint_update_prompt()` to reconcile only `SOP Blueprint.sop` in `src/awd_builder/scaffold/prompts.py`
- [X] T023 [US4] Update `sync_blueprint()` to resolve `blueprint.yaml` via `resolve_blueprint_file()`, load/validate with `load_blueprint()` / `validate_blueprint()`, and preserve read-only SOPs in `src/awd_builder/scaffold/blueprint_sync.py` (depends on T004, T005, T022)
- [X] T024 [US4] Update `run_sync()` in `src/awd_builder/cli/commands/blueprint.py` to use `resolve_blueprint_file()` (depends on T023)

**Checkpoint**: `blueprint sync` cleanly maintains `blueprint.yaml` without touching SOPs or `workflow-plan.yaml`.

---

## Phase 7: User Story 5 - Interactive Interview Without SOP Files (Priority: P3)

**Goal**: Interactive `awd-builder scaffold interview` without `--sop-file` also writes `blueprint.yaml` first so `awd-builder scaffold init` uniformly generates `workflow-plan.yaml`.

**Independent Test**: Run `run_interview()` without `--sop-file`, complete Q&A, and verify `blueprint.yaml` is written and passes `validate_blueprint()`.

### Tests for User Story 5

- [X] T025 [P] [US5] Update failing tests in `tests/scaffold/test_interview.py` so interactive non-SOP `run_interview()` writes `blueprint.yaml` (validated by `validate_blueprint()`) instead of `workflow-plan.yaml`

### Implementation for User Story 5

- [X] T026 [US5] Update `build_interview_prompt()` in `src/awd_builder/scaffold/interview.py` to produce `blueprint.yaml` (`SOP Blueprint.sop` per `data-model.md`, no `agents`/`skills`/`commands`) so `scaffold init` uniformly generates `workflow-plan.yaml` (depends on T004, T011)

**Checkpoint**: Both SOP-driven and interactive non-SOP interviews follow the uniform 3-step pipeline.

---

## Phase 8: Polish & Cross-Cutting Concerns

**Purpose**: Help snapshots, documentation, and full-suite verification

- [X] T027 [P] Update CLI help snapshots in `tests/fixtures/help/` (`awd-builder_scaffold_init.txt`, `awd-builder_scaffold_interview.txt`, `awd-builder_blueprint_sync.txt`) and verify `tests/cli/test_help_snapshot.py` passes
- [X] T028 [P] Update `README.md` Quick start and Command reference to document the 3-step pipeline (`scaffold interview` → `scaffold init` → `scaffold run`) and `blueprint sync`
- [X] T029 Run full test suite (`.venv\Scripts\python.exe -m unittest discover -s tests -t .`), run `ruff check` (if installed in `.venv`), and verify `specs/004-sop-blueprint-workflow-plan/quickstart.md` scenarios

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — starts immediately
- **Foundational (Phase 2)**: Depends on Phase 1 — BLOCKS all user stories
- **User Story 1 (Phase 3, P1)**: Depends on Phase 2
- **User Story 2 (Phase 4, P1)**: Depends on Phase 2 (and integrates with US1's `blueprint.yaml` output)
- **User Story 3 (Phase 5, P2)**: Depends on Phase 2 (`resolve_plan_file()` change)
- **User Story 4 (Phase 6, P2)**: Depends on Phase 2 (`resolve_blueprint_file()`, `load_blueprint()`, `validate_blueprint()`)
- **User Story 5 (Phase 7, P3)**: Depends on Phase 2 and US1 (`run_interview()` defaulting to `blueprint.yaml`)
- **Polish (Phase 8)**: Depends on all user stories being complete

### Parallel Opportunities

- **Phase 2**: `T002` and `T003` can run in parallel.
- **Phase 3 (US1)**: `T006`, `T007`, `T008` (tests) can run in parallel; `T009` and `T010` can run in parallel.
- **Phase 4 (US2)**: `T013` and `T014` (tests) can run in parallel.
- **Phase 6 (US4)**: `T020` and `T021` (tests) can run in parallel.
- **Phase 8**: `T027` and `T028` can run in parallel.

---

## Parallel Example: User Story 1

```bash
# Run US1 test tasks in parallel:
Task: "Update/add failing tests for SOP-driven run_interview() in tests/scaffold/test_sop_interview.py"
Task: "Update/add failing tests for read-only SOPs in tests/scaffold/test_clarification_writeback.py"
Task: "Add failing CLI tests for scaffold interview in tests/cli/test_scaffold_sop.py"

# Run US1 independent implementation tasks in parallel:
Task: "Update build_sop_blueprint_prompt() in src/awd_builder/scaffold/prompts.py"
Task: "Disable Layer 1 writeback in src/awd_builder/scaffold/sop_ingest.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 + User Story 2)

1. Complete Phase 1 (Setup) + Phase 2 (Foundational loader/validator split).
2. Complete Phase 3 (US1: `scaffold interview` → `blueprint.yaml`) and Phase 4 (US2: `scaffold init` → `workflow-plan.yaml`).
3. **STOP and VALIDATE**: Verify the full `interview` → `init` → `run` flow works end-to-end.
4. Deliver Phases 5–7 (`scaffold run` default resolution, `blueprint sync`, interactive non-SOP `interview`) and Phase 8 (help snapshots, `README.md`, full suite).
