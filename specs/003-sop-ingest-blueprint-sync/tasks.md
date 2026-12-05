---

description: "Task list for Multi-Format SOP Ingestion and Blueprint Sync"
---

# Tasks: Multi-Format SOP Ingestion and Blueprint Sync

**Input**: Design documents from `/specs/003-sop-ingest-blueprint-sync/`  
**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/cli-contract.md](contracts/cli-contract.md), [contracts/plan-schema.md](contracts/plan-schema.md), [quickstart.md](quickstart.md)

**Tests**: Required per project Constitution Principle II (Test-First Quality). Every behavior change has hermetic `unittest` coverage written before or alongside implementation.

**Organization**: Tasks are grouped by user story (`US1`–`US3`) so each story can be implemented, tested, and verified independently.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: User story label (`[US1]`, `[US2]`, `[US3]`)
- Every task includes exact file paths and citations to `data-model.md` (`Entity.field`)

---

## Phase 1: Setup (Shared Constants & Plan Resolution)

**Purpose**: Add shared constants for `blueprint.yaml`, SOP source kinds, and multimodal generator capabilities.

- [X] T001 Add `BLUEPRINT_FILE = "blueprint.yaml"`, `SOP_SOURCE_KINDS`, and `multimodal_sop` capability metadata to `HARNESS_CAPABILITIES` in `src/awd_builder/core/constants.py`

---

## Phase 2: Foundational (Plan File Resolution & `sop.sources` Validation)

**Purpose**: Support `blueprint.yaml` alongside `workflow-plan.yaml` and validate `sop.sources` fingerprints safely.

**⚠️ CRITICAL**: No user story implementation can begin until this phase is complete.

- [X] T002 Write failing unit tests for `resolve_plan_file()` (`blueprint.yaml` -> `workflow-plan.yaml`) and `sop.sources` validation (`path`, `sha256`, `kind`) in `tests/plan/test_blueprint_sources.py`
- [X] T003 Implement `resolve_plan_file()` (`PlanFileResolution` in `data-model.md`) in `src/awd_builder/plan/loader.py`
- [X] T004 Implement `check_sop_sources()` validating `SOPSourceRecord.path`, `SOPSourceRecord.sha256`, and `SOPSourceRecord.kind` (`data-model.md`) in `src/awd_builder/plan/validation.py`

**Checkpoint**: `blueprint.yaml` and `workflow-plan.yaml` both resolve cleanly and validate `sop.sources`.

---

## Phase 3: User Story 1 - Ingest Existing Multi-Format SOP Documents (Priority: P1) 🎯 MVP

**Goal**: Allow domain experts to supply existing SOPs in `.md`/`.txt`/`.rst`, `.docx`, `.pdf`, or image formats (including multiple files together) to propose a workflow blueprint, with clear warnings when a generator lacks multimodal support.

**Independent Test**: Pass `.md`, `.docx` (stdlib zip XML), `.pdf`, and `.png` SOPs via `--sop-file` (including multi-file), verify extracted text + binary references + `sop.sources` SHA-256 recording, and verify non-multimodal generator warnings.

### Tests for User Story 1

- [X] T005 [P] [US1] Write failing unit tests for `.md`/`.txt`, `.docx` XML extraction, `.pdf`/image referencing, corrupt/empty file errors, and multimodal warnings in `tests/scaffold/test_sop_ingest.py`
- [X] T006 [P] [US1] Write failing CLI contract tests for repeatable `--sop-file` and `--blueprint` on `awd-builder scaffold interview` in `tests/cli/test_scaffold_multiformat.py`

### Implementation for User Story 1

- [X] T007 [US1] Create `src/awd_builder/scaffold/sop_ingest.py` producing `IngestedSOP` (`IngestedSOP.sources`, `IngestedSOP.extracted_text`, `IngestedSOP.binary_refs` in `data-model.md`) using UTF-8 text reading, stdlib `zipfile` + `xml.etree.ElementTree` for `.docx`, and safe-path + SHA-256 fingerprinting for `.pdf`/images
- [X] T008 [US1] Update `build_sop_blueprint_prompt()` in `src/awd_builder/scaffold/prompts.py` to include extracted text and multimodal file references
- [X] T009 [US1] Update `collect_interview_answers()` and `run_interview()` in `src/awd_builder/scaffold/interview.py` to accept multiple `sop_files`, emit multimodal warnings, and write `sop.sources`
- [X] T010 [US1] Wire repeatable `--sop-file` (`action="append"`) and `--blueprint` into `src/awd_builder/cli/commands/scaffold.py` (and update help snapshot if needed)

**Checkpoint**: User Story 1 is independently functional and testable—domain experts can ingest multi-format SOPs directly into a blueprint.

---

## Phase 4: User Story 2 - Keep Domain SOP Separate from Blueprint and Persist Clarifications (Priority: P1)

**Goal**: Persist resolved `open_questions` answers back to Layer 1 (appending to editable Markdown/text SOPs or creating `<sop-stem>.clarifications.md` for binary SOPs) without mutating binary source files, while keeping `workflow-plan.yaml` backward compatible.

**Independent Test**: Resolve `open_questions` for both a `.md` SOP and a `.pdf` SOP, verify answers are written to the `.md` file or `.clarifications.md` respectively, verify `.pdf` bytes are untouched, and verify `sop.sources` updates its SHA-256 records.

### Tests for User Story 2

- [X] T011 [P] [US2] Write failing unit tests for Layer 1 clarification write-back (`ClarificationEntry` to `.md` vs `.clarifications.md` for binary `.docx`/`.pdf`/images) in `tests/scaffold/test_clarification_writeback.py`

### Implementation for User Story 2

- [X] T012 [US2] Implement `persist_clarifications()` handling `ClarificationEntry.question` and `ClarificationEntry.answer` (`data-model.md`) in `src/awd_builder/scaffold/sop_ingest.py`
- [X] T013 [US2] Update `review_blueprint()` in `src/awd_builder/scaffold/interview.py` to call `persist_clarifications()` when `open_questions` are answered and refresh `sop.sources` digests
- [X] T014 [US2] Update `scaffold`, `sync`, `switch`, and `evals` CLI plan-file defaults to use `resolve_plan_file()` in `src/awd_builder/cli/commands/scaffold.py`, `src/awd_builder/cli/commands/sync.py`, and `src/awd_builder/cli/commands/switch.py`

**Checkpoint**: User Stories 1 and 2 work together—Layer 1 domain truth and clarifications stay cleanly separated from Layer 2 `blueprint.yaml`.

---

## Phase 5: User Story 3 - Reconcile SOP Updates into Reviewable Blueprint Diffs (Priority: P2)

**Goal**: Detect when tracked Layer 1 `sop.sources` change, propose an updated Layer 2 blueprint preserving stable step IDs and customizations where valid, show a unified diff, and gate downstream generation until approved.

**Independent Test**: Modify a tracked `.md` SOP, run `awd-builder blueprint sync`, verify drift detection (`modified`), unified diff output, `blueprint_approved: false` reset until accepted, and no-op behavior when `unchanged`.

### Tests for User Story 3

- [X] T015 [P] [US3] Write failing unit tests for `BlueprintDriftStatus` (`unchanged`, `modified`, `missing_source`) and incremental blueprint diff generation in `tests/scaffold/test_blueprint_sync.py`
- [X] T016 [P] [US3] Write failing CLI tests for `awd-builder blueprint sync` (`--dry-run`, `--approve`, unchanged no-op) in `tests/cli/test_blueprint_cli.py`

### Implementation for User Story 3

- [X] T017 [P] [US3] Add `build_blueprint_update_prompt()` in `src/awd_builder/scaffold/prompts.py`
- [X] T018 [US3] Create `src/awd_builder/scaffold/blueprint_sync.py` implementing drift detection (`BlueprintDriftStatus` in `data-model.md`), incremental proposal generation, unified diff display, and approval gating
- [X] T019 [US3] Create `src/awd_builder/cli/commands/blueprint.py` and register `blueprint` subcommand in `src/awd_builder/cli/main.py` (updating CLI help snapshot in `tests/fixtures/help/`)

**Checkpoint**: All 3 user stories are independently complete and testable.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Documentation, quickstart validation, and full test suite verification.

- [X] T020 [P] Update `README.md` and `docs/architecture.md` with multi-format SOP ingestion, `blueprint.yaml`, clarification write-back, and `awd-builder blueprint sync`
- [X] T021 Run quickstart scenarios in `specs/003-sop-ingest-blueprint-sync/quickstart.md` and full test suite (`$env:PYTHONPATH="src"; python -m unittest discover -s tests`)

---

## Dependencies & Execution Order

- **Setup (Phase 1)**: Starts immediately (`T001`).
- **Foundational (Phase 2)**: Depends on Phase 1 (`T001`) — BLOCKS all user stories.
- **US1 (Phase 3, P1)**: Depends on Phase 2.
- **US2 (Phase 4, P1)**: Depends on Phase 2 and `US1` (`T007`, `T009`).
- **US3 (Phase 5, P2)**: Depends on Phase 2, `US1` (`T007`), and `US2` (`T012`).
- **Polish (Phase 6)**: Depends on `US1`–`US3`.

### Parallel Opportunities

- `T005` and `T006` in US1 can run in parallel before `T007`–`T010`.
- `T015`, `T016`, and `T017` in US3 can run in parallel before `T018`–`T019`.

### MVP Scope

- **Phases 1–4 (`T001`–`T014`)** deliver multi-format SOP ingestion, `blueprint.yaml` support, and non-destructive Layer 1 clarification write-back.
