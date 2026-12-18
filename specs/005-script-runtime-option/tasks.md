---

description: "Task list for Configurable Script Runtime Defaulting to Shell"
---

# Tasks: Configurable Script Runtime Defaulting to Shell

**Input**: Design documents from `/specs/005-script-runtime-option/`  
**Prerequisites**: [plan.md](file:///C:/Projects/awd-builder/specs/005-script-runtime-option/plan.md), [spec.md](file:///C:/Projects/awd-builder/specs/005-script-runtime-option/spec.md), [research.md](file:///C:/Projects/awd-builder/specs/005-script-runtime-option/research.md), [data-model.md](file:///C:/Projects/awd-builder/specs/005-script-runtime-option/data-model.md), [workflow-plan-script-runtime.md](file:///C:/Projects/awd-builder/specs/005-script-runtime-option/contracts/workflow-plan-script-runtime.md)

**Tests**: Required by Constitution Principle II (Test-First Quality). Write unit tests first and confirm they fail before implementing each behavior change.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Verify baseline test suite before making changes

- [X] T001 Run existing test suite with `.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py"` to establish a clean baseline

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Centralize the default script runtime constant and resolution helper used by all user stories

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [X] T002 Define `DEFAULT_SCRIPT_RUNTIME = "shell"` and `resolve_script_runtime(script, plan=None)` in `src/awd_builder/core/constants.py` resolving `Script Definition.runtime`, then `Workflow Plan.script_runtime`, then `"shell"` per `data-model.md`
- [X] T003 Export `DEFAULT_SCRIPT_RUNTIME` and `resolve_script_runtime` in `src/awd_builder/plan/validation.py` and wire `check_scripts()` to use `DEFAULT_SCRIPT_RUNTIME` when `Script Definition.runtime` (per `data-model.md`) is omitted

**Checkpoint**: Foundation ready — user story implementation can now begin

---

## Phase 3: User Story 1 - Default Script Runtime Is Shell (Priority: P1) 🎯 MVP

**Goal**: Scripts with no runtime specified default to `shell` (`run.sh` and `sh` gate/invocation commands) across scaffolding, reconciliation, prompts, and sync.

**Independent Test**: Create a `workflow-plan.yaml` with a script omitting `runtime` and no `script_runtime`; run scaffolding and sync; verify `spec.yaml` records `runtime: shell` and `entrypoint: run.sh`, `run.sh` is created, and synced gate instructions use `sh`.

### Tests for User Story 1

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [X] T004 [P] [US1] Add unit tests in `tests/scaffold/test_scripts_gates.py` verifying omitted `Script Definition.runtime` scaffolds `shell` / `run.sh` and `sync` emits `sh` command when `Canonical Script Specification.runtime` is omitted
- [X] T005 [P] [US1] Add unit tests in `tests/scaffold/test_enhance_unified.py` verifying omitted `Script Definition.runtime` defaults to `shell` / `run.sh` during plan reconciliation

### Implementation for User Story 1

- [X] T006 [P] [US1] Update `script_entrypoint()`, `scaffold_scripts_and_gates()`, and `run_script()` in `src/awd_builder/scaffold/scripts.py` to default `Canonical Script Specification.runtime` and `Canonical Script Specification.entrypoint` (per `data-model.md`) to `DEFAULT_SCRIPT_RUNTIME` (`shell` -> `run.sh`)
- [X] T007 [P] [US1] Update `_script_command()` in `src/awd_builder/sync/gates.py` to default omitted `Canonical Script Specification.runtime` (per `data-model.md`) to `DEFAULT_SCRIPT_RUNTIME` (`sh`)
- [X] T008 [P] [US1] Update `_format_wiring_context()` and `build_script_prompt()` in `src/awd_builder/scaffold/prompts.py` to default omitted `Script Definition.runtime` (per `data-model.md`) via `resolve_script_runtime()`
- [X] T009 [US1] Update script scaffolding and migration fallbacks in `src/awd_builder/scaffold/reconcile.py` to use `resolve_script_runtime()` instead of `"python"`

**Checkpoint**: User Story 1 is independently functional and testable (MVP complete)

---

## Phase 4: User Story 2 - Choose Between Python, Node, or Shell in `workflow-plan.yaml` (Priority: P1)

**Goal**: Authors can set `script_runtime` (`python`, `node`, or `shell`) at the `workflow-plan.yaml` root as a plan-wide default, override it per script via `scripts[].runtime`, and see the option documented in plan synthesis prompts.

**Independent Test**: Validate, scaffold, and sync `workflow-plan.yaml` files with `script_runtime: node` (and a per-script `runtime: python` override) and verify each script receives the expected runtime, entrypoint, and sync command.

### Tests for User Story 2

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [X] T010 [P] [US2] Add unit tests in `tests/plan/test_sop_validation.py` verifying valid `Workflow Plan.script_runtime` values (`python`, `node`, `shell`) and `Workflow Plan.scripts` coexistence
- [X] T011 [P] [US2] Add unit tests in `tests/scaffold/test_scripts_gates.py` verifying `Workflow Plan.script_runtime` inheritance and per-script `Script Definition.runtime` override across scaffold and sync
- [X] T012 [P] [US2] Add unit tests in `tests/scaffold/test_enhance_unified.py` verifying changing `Workflow Plan.script_runtime` migrates script entrypoints and updates `spec.yaml`

### Implementation for User Story 2

- [X] T013 [US2] Pass `plan` to `resolve_script_runtime(script, plan)` in `src/awd_builder/scaffold/scripts.py` (`scaffold_scripts_and_gates`) so `Workflow Plan.script_runtime` and `Script Definition.runtime` (per `data-model.md`) resolve in precedence order
- [X] T014 [P] [US2] Pass `plan` to `resolve_script_runtime(script, plan)` in `src/awd_builder/scaffold/reconcile.py` for both `old_plan` and `new_plan` during reconciliation
- [X] T015 [P] [US2] Pass `plan` context to `build_prompt()` / `_format_wiring_context()` in `src/awd_builder/scaffold/workflow.py` and `src/awd_builder/scaffold/prompts.py` so prompt wiring reflects `Workflow Plan.script_runtime`
- [X] T016 [US2] Update `build_sop_blueprint_prompt()` and plan prompt templates in `src/awd_builder/scaffold/prompts.py` to document `script_runtime` (`python | node | shell`, default `shell`) and `scripts[].runtime`

**Checkpoint**: User Stories 1 and 2 both work independently and together

---

## Phase 5: User Story 3 - Reject Unsupported Script Runtimes Early (Priority: P2)

**Goal**: Invalid `script_runtime` or `scripts[].runtime` values in `workflow-plan.yaml` fail validation immediately with a clear `WorkflowError` listing `python, node, shell`.

**Independent Test**: Pass invalid values (e.g., `"ruby"`, `""`, `"Shell"`, `None`, `123`) for `script_runtime` or `scripts[].runtime` to `validate_plan()` and verify `WorkflowError` is raised with `python, node, shell` in the message.

### Tests for User Story 3

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [X] T017 [P] [US3] Add unit tests in `tests/plan/test_sop_validation.py` and `tests/scaffold/test_scripts_gates.py` for invalid `Workflow Plan.script_runtime` and `Script Definition.runtime` values (`ruby`, `""`, `"Shell"`, `None`, `123`)

### Implementation for User Story 3

- [X] T018 [US3] Implement strict `Workflow Plan.script_runtime` validation in `validate_plan()` and `Script Definition.runtime` validation in `check_scripts()` in `src/awd_builder/plan/validation.py` per `data-model.md` and `contracts/workflow-plan-script-runtime.md` (distinguishing omitted key from explicit `None`/non-string/unknown values)

**Checkpoint**: All three user stories are complete and independently verified

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Documentation updates and full verification

- [X] T019 [P] Update `README.md` (section 7 "Deterministic scripts and gates") to document `script_runtime` (`python | node | shell`, default `shell`) and per-script `runtime`
- [X] T020 Run full test suite `.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py"` and verify `specs/005-script-runtime-option/quickstart.md` scenarios pass

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — start immediately.
- **Foundational (Phase 2)**: Depends on Phase 1 — BLOCKS all user stories.
- **User Story 1 (Phase 3, P1)**: Depends on Phase 2.
- **User Story 2 (Phase 4, P1)**: Depends on Phase 2 (and integrates cleanly after US1's `scripts.py` / `reconcile.py` / `prompts.py` updates).
- **User Story 3 (Phase 5, P2)**: Depends on Phase 2 (can run in parallel with US1/US2 since it focuses on `validation.py`).
- **Polish (Phase 6)**: Depends on Phases 3, 4, and 5.

### Parallel Opportunities

- Within **US1**: Test tasks `T004` and `T005` run in parallel; implementation tasks `T006`, `T007`, and `T008` touch separate files and run in parallel.
- Within **US2**: Test tasks `T010`, `T011`, and `T012` run in parallel; `T014` and `T015` touch separate files and run in parallel.
- **US3** (`T017`, `T018`) can be developed in parallel with **US1**/**US2** once Phase 2 is done.

---

## Parallel Example: User Story 1

```text
# Tests first (parallel):
T004: tests/scaffold/test_scripts_gates.py
T005: tests/scaffold/test_enhance_unified.py

# Implementation (parallel across separate modules):
T006: src/awd_builder/scaffold/scripts.py
T007: src/awd_builder/sync/gates.py
T008: src/awd_builder/scaffold/prompts.py
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1 (Setup) and Phase 2 (Foundational).
2. Complete Phase 3 (User Story 1: default `shell` runtime).
3. Run `tests/scaffold/test_scripts_gates.py` and `tests/scaffold/test_enhance_unified.py` to validate MVP.

### Incremental Delivery

1. Add Phase 4 (User Story 2: plan-level `script_runtime` + per-script `runtime` override + prompt docs).
2. Add Phase 5 (User Story 3: strict validation & actionable `WorkflowError`s).
3. Complete Phase 6 (README + full test suite verification).
