---

description: "Task list for SOP-First Workflow Builder implementation"
---

# Tasks: SOP-First Workflow Builder

**Input**: Design documents from `/specs/002-sop-first-workflow-builder/`  
**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/cli-contract.md](contracts/cli-contract.md), [contracts/plan-schema.md](contracts/plan-schema.md), [quickstart.md](quickstart.md)

**Tests**: Required per project Constitution Principle II (Test-First Quality). Every behavior change has hermetic `unittest` coverage written before or alongside implementation.

**Organization**: Tasks are grouped by user story (`US1`–`US4`) so each story can be implemented, tested, and verified independently.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: User story label (`[US1]`, `[US2]`, `[US3]`, `[US4]`)
- Every task includes exact file paths and, where applicable, citations to `data-model.md` (`Entity.field`)

---

## Phase 1: Setup (Shared Constants & Template Baseline)

**Purpose**: Add shared constants and baseline template structure needed across phases.

- [ ] T001 Add `CANONICAL_MANIFEST` path constant (`Path(".awd-builder/canonical-manifest.json")`) and `CAPABILITY_LEVELS` / `HARNESS_CAPABILITIES` structure in `src/awd_builder/core/constants.py`
- [ ] T002 [P] Update `src/awd_builder/resources/templates/workflow-plan.template.yaml` with a domain-neutral optional `sop:` example comment block while keeping existing component-only plans valid
- [ ] T003 [P] Verify package-data loading for templates in `tests/test_package_data.py`

---

## Phase 2: Foundational (Backward-Compatible SOP & Provenance Plan Model)

**Purpose**: Extend `workflow-plan.yaml` validation and accessors so both legacy component-only plans and SOP-annotated plans load, validate, and round-trip cleanly.

**⚠️ CRITICAL**: No user story implementation can begin until this phase is complete.

- [ ] T004 Write failing unit tests for optional `sop:` validation, safe `sop.source_file` path checks, unique kebab-case `sop.steps[].id`, `open_questions` vs `blueprint_approved` guard, `sop_steps` reference checks, and legacy component-only plan compatibility in `tests/plan/test_sop_validation.py`
- [ ] T005 Implement `check_sop()` and `check_sop_steps_refs()` in `src/awd_builder/plan/validation.py` enforcing `data-model.md` `SOPSpec.summary`, `SOPSpec.trigger`, `SOPSpec.actors`, `SOPSpec.source_file`, `SOPSpec.blueprint_approved`, `SOPSpec.open_questions`, `SOPSpec.steps`, `SOPStep.id`, `SOPStep.title`, `SOPStep.responsibility`, `SOPStep.agent_required`, `SOPStep.mapping` (`StepMapping.commands`, `StepMapping.agents`, `StepMapping.skills`, `StepMapping.scripts`, `StepMapping.gates`, `StepMapping.evals`), and `SOPStep.rationale`
- [ ] T006 [P] Add `workflow_sop()` and `component_sop_steps()` accessors in `src/awd_builder/plan/exclusions.py`

**Checkpoint**: Legacy component-only plans and SOP-first plans both validate and expose structured step/mapping data.

---

## Phase 3: User Story 1 - Author and Review Workflow Blueprint from an SOP (Priority: P1) 🎯 MVP

**Goal**: Enable a domain expert to describe an SOP in plain domain language, answer targeted clarification questions for missing/ambiguous policy without invented thresholds, and review/edit a readable workflow blueprint before any backend files are generated.

**Independent Test**: Run guided authoring on a non-software SOP with an ambiguous eligibility rule, answer the clarification prompt, inspect the readable blueprint (step responsibilities, exceptions, checkpoints, proposed pieces, rationales), edit/accept a mapping, and verify `--dry-run` or pre-approval exits without writing `.awd-builder/canonical/` files.

### Tests for User Story 1

- [ ] T007 [P] [US1] Write failing unit tests for SOP-first discovery, targeted clarification prompts (no invented thresholds/approvers), readable blueprint rendering, mapping edits, and pre-approval generation block in `tests/scaffold/test_sop_interview.py`
- [ ] T008 [P] [US1] Write failing CLI contract tests for `awd-builder scaffold --interview --sop-file --dry-run --approve` in `tests/cli/test_scaffold_sop.py`

### Implementation for User Story 1

- [ ] T009 [P] [US1] Add domain-agnostic SOP analysis and clarification prompt builders in `src/awd_builder/scaffold/prompts.py`
- [ ] T010 [US1] Evolve `src/awd_builder/scaffold/interview.py` to collect SOP facts (`SOPSpec.summary`, `SOPSpec.trigger`, `SOPSpec.actors`, `SOPSpec.steps` in `data-model.md`), surface `SOPSpec.open_questions` for policy gaps without inventing rules, render a domain-readable blueprint with `SOPStep.mapping` and `SOPStep.rationale`, allow interactive step/mapping edits, and gate `SOPSpec.blueprint_approved`
- [ ] T011 [US1] Wire `--sop-file`, `--dry-run`, and `--approve` flags into `src/awd_builder/cli/commands/scaffold.py` per `contracts/cli-contract.md`

**Checkpoint**: User Story 1 is independently functional and testable—domain experts can author, clarify, and review an SOP blueprint without generating backend files prematurely.

---

## Phase 4: User Story 2 - Generate Traceable Backend Components and Preserve Manual Authoring (Priority: P1)

**Goal**: Generate or update canonical backend components from an accepted blueprint with explicit SOP step traceability, keep manual/advanced authoring working on the same canonical source, and protect manually customized canonical files with diffs on regeneration.

**Independent Test**: Generate backend components from an accepted blueprint, verify `sop_steps` traceability in `workflow-plan.yaml` and `.awd-builder/canonical-manifest.json`, manually customize a canonical file, update the SOP and regenerate, and verify the diff is displayed without overwriting the customization; also verify an existing component-only plan scaffolds and publishes without conversion.

### Tests for User Story 2

- [ ] T012 [P] [US2] Write failing unit tests for canonical manifest digest tracking, `sop_steps` provenance propagation, agentless/multi-piece step generation, and manual customization diff protection in `tests/scaffold/test_canonical_manifest.py`
- [ ] T013 [P] [US2] Write failing integration tests for blueprint-to-backend generation and legacy manual plan coexistence in `tests/scaffold/test_sop_generation.py`

### Implementation for User Story 2

- [ ] T014 [P] [US2] Implement `CanonicalManifest` (`CanonicalManifest.version`, `CanonicalManifest.files`, `CanonicalFileRecord.sha256`, `CanonicalFileRecord.origin`, `CanonicalFileRecord.sop_steps` in `data-model.md`) load, save, safe-path check, and unified diff helpers in `src/awd_builder/scaffold/manifest.py`
- [ ] T015 [US2] Update `src/awd_builder/scaffold/workflow.py` to require `SOPSpec.blueprint_approved` (`data-model.md`) for `sop:` plans, generate only mapped components/scripts/gates (skipping agent creation when `SOPStep.agent_required` is `false`), record `sop_steps` provenance, and protect customized files via `src/awd_builder/scaffold/manifest.py`
- [ ] T016 [US2] Update `src/awd_builder/cli/commands/scaffold.py` to display proposed diffs and protected-file summaries during regeneration

**Checkpoint**: User Stories 1 and 2 work together end-to-end—blueprints generate traceable canonical components, and manual customizations and legacy plans are preserved.

---

## Phase 5: User Story 3 - Switch Supported Harnesses with Honest Capability Reporting (Priority: P2)

**Goal**: Allow switching between deliberately supported harnesses without losing the SOP, domain knowledge, approvals, or evaluations, while reporting native vs. instruction-based vs. partial vs. unsupported capabilities honestly before publication.

**Independent Test**: Switch a workflow containing script and approval gates from `claude-code` to `codex` (and `antigravity`), run `awd-builder sync`, verify `sop:`, canonical components, and `evals/outcomes.yaml` remain intact, and verify the capability report explicitly flags prompt-only/unsupported controls without labeling them as enforced.

### Tests for User Story 3

- [ ] T017 [P] [US3] Write failing unit tests for `HARNESS_CAPABILITIES` coverage of all 7 `WORKFLOW_HARNESS_NAMES` and capability report formatting in `tests/sync/test_capabilities.py`
- [ ] T018 [P] [US3] Write failing CLI/sync tests for harness switching preserving SOP/evals and emitting pre-publication capability warnings in `tests/cli/test_switch_capabilities.py`

### Implementation for User Story 3

- [ ] T019 [P] [US3] Populate `HARNESS_CAPABILITIES` in `src/awd_builder/core/constants.py` covering `HarnessCapabilityProfile.harness`, `HarnessCapabilityProfile.agents`, `HarnessCapabilityProfile.skills`, `HarnessCapabilityProfile.commands`, `HarnessCapabilityProfile.script_gates`, `HarnessCapabilityProfile.approval_gates`, and `HarnessCapabilityProfile.notes` (`data-model.md`)
- [ ] T020 [US3] Create `src/awd_builder/sync/capabilities.py` to evaluate workflow controls against `HARNESS_CAPABILITIES` and format pre-publication capability reports
- [ ] T021 [US3] Refactor `src/awd_builder/sync/gates.py` and `src/awd_builder/sync/outputs.py` to consume `src/awd_builder/sync/capabilities.py` instead of hardcoded harness sets
- [ ] T022 [US3] Update `src/awd_builder/cli/commands/sync.py` and `src/awd_builder/cli/commands/switch.py` to print the capability report before/during publication

**Checkpoint**: Harness switching preserves all SOP/domain artifacts and reports exact enforcement limitations.

---

## Phase 6: User Story 4 - Evaluate Workflow Behavior Against Domain Examples (Priority: P2)

**Goal**: Connect version-controlled normal, edge, and negative domain examples in `evals/outcomes.yaml` and run traces to SOP steps, reporting SOP adherence, gate behavior, and missing-information escalation quality.

**Independent Test**: Run `awd-builder evals run --suite outcomes` on an `evals/outcomes.yaml` with `normal`, `edge`, and `negative` cases citing `sop_step`, `expected_escalation`, and `expected_gate_action`, and verify the report and trace records include SOP step and escalation outcomes.

### Tests for User Story 4

- [ ] T023 [P] [US4] Write failing unit tests for `OutcomeCase` SOP extensions (`sop_step`, `case_type`, `expected_escalation`, `expected_gate_action`) and negative/escalation assertions in `tests/evals/test_sop_outcomes.py`
- [ ] T024 [P] [US4] Write failing unit tests for optional `sop_step` recording in `tests/core/test_trace_sop.py`

### Implementation for User Story 4

- [ ] T025 [P] [US4] Extend `src/awd_builder/core/trace.py` to accept optional `sop_step` on run trace events
- [ ] T026 [US4] Extend `load_outcome_cases()` and execution checks in `src/awd_builder/evals/outcomes.py` to validate and evaluate `OutcomeCase.sop_step`, `OutcomeCase.case_type`, `OutcomeCase.expected_escalation`, and `OutcomeCase.expected_gate_action` (`data-model.md`)
- [ ] T027 [US4] Update `src/awd_builder/evals/report.py` to summarize SOP step coverage, gate behavior, and missing-information escalation results

**Checkpoint**: All 4 user stories are independently complete and testable.

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: Final verification, documentation updates, and full test/lint pass across the repository.

- [ ] T028 [P] Update `README.md` and `docs/architecture.md` with SOP-first authoring, blueprint review, customization protection, and harness capability reporting guidance
- [ ] T029 Run quickstart validation scenarios from `specs/002-sop-first-workflow-builder/quickstart.md`
- [ ] T030 Run full test suite (`.venv\Scripts\python.exe -m unittest discover -s tests`) and linter (`.venv\Scripts\ruff.exe check src tests`)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — starts immediately.
- **Foundational (Phase 2)**: Depends on Phase 1 (`T001`) — BLOCKS all user stories (`US1`–`US4`).
- **User Story 1 (Phase 3, P1)**: Depends on Phase 2.
- **User Story 2 (Phase 4, P1)**: Depends on Phase 2 (and integrates cleanly with `US1`'s `blueprint_approved` flag).
- **User Story 3 (Phase 5, P2)**: Depends on Phase 1 (`T001`) and Phase 2; independent of `US1`/`US2` implementation details.
- **User Story 4 (Phase 6, P2)**: Depends on Phase 2; independent of `US1`–`US3`.
- **Polish (Phase 7)**: Depends on all desired user stories being complete.

### Parallel Opportunities

- **Phase 1**: `T002` and `T003` can run in parallel with or after `T001`.
- **Phase 2**: `T006` can run in parallel with `T005` once `T004` is written.
- **Phase 3 (US1)**: `T007`, `T008`, and `T009` can run in parallel before `T010` and `T011`.
- **Phase 4 (US2)**: `T012`, `T013`, and `T014` can run in parallel before `T015` and `T016`.
- **Phase 5 (US3)**: `T017`, `T018`, and `T019` can run in parallel before `T020`–`T022`.
- **Phase 6 (US4)**: `T023`, `T024`, and `T025` can run in parallel before `T026` and `T027`.

### Parallel Example: User Story 1

```text
# Launch tests and prompt builder in parallel:
T007: tests/scaffold/test_sop_interview.py
T008: tests/cli/test_scaffold_sop.py
T009: src/awd_builder/scaffold/prompts.py

# Then implement interview and CLI wiring sequentially:
T010: src/awd_builder/scaffold/interview.py
T011: src/awd_builder/cli/commands/scaffold.py
```

---

## Implementation Strategy

### MVP First (User Story 1 + User Story 2)

1. Complete Phase 1 (Setup) and Phase 2 (Foundational plan model).
2. Complete Phase 3 (US1: SOP-first discovery, clarification, blueprint review).
3. Complete Phase 4 (US2: Traceable generation and customization protection).
4. **STOP and VALIDATE**: Test US1 and US2 independently against `quickstart.md` Scenarios 1 & 2 and legacy plan compatibility.

### Incremental Delivery

1. Setup + Foundational → backward-compatible SOP plan model ready.
2. Add US1 → domain experts can author and review SOP blueprints.
3. Add US2 → blueprints generate traceable canonical files with diff protection.
4. Add US3 → harness switching with honest capability reporting.
5. Add US4 → SOP-linked outcome evaluations and run traces.
6. Polish → docs, quickstart validation, full `unittest` + `ruff` pass.
