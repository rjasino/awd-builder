---

description: "Task list for SOP Onboarding & Layered Context implementation"
---

# Tasks: SOP Onboarding & Layered Context

**Input**: Design documents from `/specs/008-sop-onboarding-context/`

**Prerequisites**: `plan.md` (required), `spec.md` (required), `research.md`, `data-model.md`, `contracts/onboarding-and-memory.md`, `quickstart.md`

**Tests**: Included per repository constitution (Principle II: Test-First Quality). Write tests first and verify they fail before implementation.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., `US1`, `US2`, `US3`, `US4`)
- Exact file paths included in every description

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Register shared constants and package-data entries for bundled onboarding assets.

- [X] T001 Add `PROFILE_FILE`, `ONBOARDING_SKILL_NAME`, `ONBOARDING_FIELD_TYPES`, `ONBOARDING_SCHEMA_FILE`, `ONBOARDING_SKILL_DIR`, and `ONBOARDING_COMMAND_FILE` constants in `src/awd_builder/core/constants.py`
- [X] T002 [P] Register `"resources/skills/workflow-onboarding/*.md"` under `[tool.setuptools.package-data]` in `pyproject.toml`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Bundled onboarding skill and command assets that US1–US4 depend on.

**⚠️ CRITICAL**: Complete before starting User Story phases.

- [X] T003 [P] Create bundled onboarding skill protocol (`start`, `status`, `update`, `reset`, completion check, secret hygiene, and schema drift rules per `contracts/onboarding-and-memory.md` and `data-model.md` Local User Profile) in `src/awd_builder/resources/skills/workflow-onboarding/SKILL.md`
- [X] T004 [P] Create `/onboard` slash command fronting `workflow-onboarding` with `$ARGUMENTS` (per `contracts/onboarding-and-memory.md`) in `src/awd_builder/resources/commands/onboard.md`
- [X] T005 Update `tests/test_package_data.py` to assert `ONBOARDING_SKILL_DIR / "SKILL.md"` and `ONBOARDING_COMMAND_FILE` exist and are non-empty

**Checkpoint**: Foundation ready — user story implementation can begin.

---

## Phase 3: User Story 1 - Required SOP Onboarding Before Workflow Use (Priority: P1) 🎯 MVP

**Goal**: Install canonical onboarding schema, skill, command, and local profile on SOP workflows only, reserve built-in names, and inject the blocking `require-onboarding` gate on rendered agents and commands (exempting `command/onboard` and `command/memory`).

**Independent Test**: Scaffold an SOP workflow with `sop.onboarding.required: true`, verify all four files are created, verify synced agents/commands include `require-onboarding` while `/onboard` and `/memory` do not, and verify non-SOP workflows receive zero onboarding files or gates.

### Tests for User Story 1

- [X] T006 [P] [US1] Add unit tests for SOP-only onboarding install, reserved names (`workflow-onboarding`, `onboard`), non-SOP skipping, `load_onboarding_gate()`, exemption of `command/onboard` and `command/memory`, and `build_outputs()` gate injection in `tests/scaffold/test_onboarding.py`

### Implementation for User Story 1

- [X] T007 [US1] Create `build_onboarding_schema()` and `install_onboarding_files()` (writing `.awd-builder/canonical/onboarding.yaml`, copying `workflow-onboarding` and `/onboard`, initializing `.awd-builder/memory/profile.json` per `data-model.md` Local User Profile fields `version`, `onboarding.required`, `onboarding.completed`, `onboarding.completed_at`, `onboarding.schema_version`, `user.role`, `user.preferences`, `context`, and skipping when `sop is None`) in `src/awd_builder/scaffold/onboarding.py`
- [X] T008 [US1] Reserve `("skill", ONBOARDING_SKILL_NAME)` and `("command", "onboard")`, add `_resolve_sop_for_onboarding()` supporting inline `plan["sop"]` and referenced `blueprint.yaml`, and call `install_onboarding_files()` in `src/awd_builder/scaffold/workflow.py`
- [X] T009 [US1] Add `ONBOARDING_EXEMPT_ROUTES`, `ONBOARDING_GATE_NAME`, and `load_onboarding_gate()` reading `.awd-builder/canonical/onboarding.yaml`, skip exempt routes in `matching_gates()`, render `kind == "onboarding"` instructions in `append_gate_instructions()`, and skip capability warnings for `kind == "onboarding"` in `src/awd_builder/sync/gates.py`
- [X] T010 [US1] Include `load_onboarding_gate(target)` in `build_outputs()` when present in `src/awd_builder/sync/outputs.py`

**Checkpoint**: User Story 1 is independently functional and testable (MVP).

---

## Phase 4: User Story 2 - Optional Onboarding Mode (Priority: P2)

**Goal**: Support `sop.onboarding.required: false` so all four onboarding artifacts remain installed for optional setup while `sync` does not inject the blocking `require-onboarding` gate.

**Independent Test**: Scaffold an SOP workflow with `sop.onboarding.required: false`, confirm all four onboarding files are created, and confirm synced agents/commands do not contain `require-onboarding`.

### Tests for User Story 2

- [X] T011 [P] [US2] Add unit tests verifying `load_onboarding_gate()` returns `None` and `build_outputs()` omits `require-onboarding` when `onboarding.yaml` sets `required: false` while onboarding files remain installed in `tests/scaffold/test_onboarding.py`

### Implementation for User Story 2

- [X] T012 [US2] Confirm `load_onboarding_gate()` respects `sop.onboarding.required` (`data-model.md` `sop.onboarding.required`) and `install_onboarding_files()` still installs all four artifacts when `required` is `False` in `src/awd_builder/sync/gates.py` and `src/awd_builder/scaffold/onboarding.py`
- [X] T013 [US2] Update `MEMORY_AGENT_POLICY` to load `.awd-builder/memory/profile.json` if present before recalling `memories.json` in `src/awd_builder/scaffold/prompts.py`

**Checkpoint**: Both required and optional onboarding modes work independently.

---

## Phase 5: User Story 3 - Capture & Evolve Onboarding in SOP Blueprints (Priority: P2)

**Goal**: Validate `sop.onboarding` in blueprints, capture onboarding metadata during blueprint creation/update prompts, and safely evolve `.awd-builder/canonical/onboarding.yaml` when `schema_version` increases without overwriting existing `profile.json` answers.

**Independent Test**: Validate valid/invalid `sop.onboarding` definitions, verify prompts emit `onboarding:` schema guidance, and verify bumping `schema_version` updates `onboarding.yaml` while preserving existing `profile.json` values.

### Tests for User Story 3

- [X] T014 [P] [US3] Add unit tests for `check_sop_onboarding()` (valid schema, `choice` missing `choices`, duplicate keys, invalid `schema_version`), prompt inclusion (`build_interview_prompt`, `build_sop_blueprint_prompt`, `build_blueprint_update_prompt`), and `schema_version` bump preserving `profile.json` in `tests/scaffold/test_onboarding.py`

### Implementation for User Story 3

- [X] T015 [US3] Add `check_sop_onboarding()` validating `sop.onboarding.required`, `sop.onboarding.schema_version`, `sop.onboarding.audience`, `sop.onboarding.prerequisites`, `sop.onboarding.checklist`, and `sop.onboarding.profile_fields` (`ProfileField.key`, `ProfileField.label`, `ProfileField.type`, `ProfileField.required`, `ProfileField.description`, `ProfileField.choices` per `data-model.md`), and call it inside `check_sop()` in `src/awd_builder/plan/validation.py`
- [X] T016 [P] [US3] Add `sop.onboarding` schema guidance to `build_interview_prompt()` in `src/awd_builder/scaffold/interview_prompt.py`
- [X] T017 [P] [US3] Add `sop.onboarding` schema guidance to `build_sop_blueprint_prompt()`, preserve keys and bump `schema_version` note in `build_blueprint_update_prompt()`, and reference `sop.onboarding` in `build_workflow_plan_from_blueprint_prompt()` in `src/awd_builder/scaffold/prompts.py`
- [X] T018 [US3] Ensure `_should_write_schema()` in `src/awd_builder/scaffold/onboarding.py` overwrites `.awd-builder/canonical/onboarding.yaml` strictly when incoming `schema_version` > existing `schema_version` and never overwrites `.awd-builder/memory/profile.json`

**Checkpoint**: SOP blueprints capture, validate, and safely evolve onboarding definitions.

---

## Phase 6: User Story 4 - Portable Export & Import of Profile and Memories (Priority: P3)

**Goal**: Document and align `/memory` and `workflow-memory` around the 3-layer context model, optional `category`/`source` memory fields, and portable v2 export/import bundles (`profile` + `memories`) with v1 backward compatibility.

**Independent Test**: Verify `workflow-memory/SKILL.md` and `commands/memory.md` specify v2 export/import (`format`, `version: 2`, `profile`, `memories`), v1 import compatibility, optional `category` and `source` fields, and diff/confirm behavior when a local profile already exists.

### Implementation for User Story 4

- [X] T019 [P] [US4] Update `src/awd_builder/resources/skills/workflow-memory/SKILL.md` with the 3-layer context model, optional `Learned Memory Entry.category` and `Learned Memory Entry.source` (`data-model.md`), and `Portable Memory Bundle` v2 export / v1+v2 import contract (`contracts/onboarding-and-memory.md`)
- [X] T020 [P] [US4] Update `src/awd_builder/resources/commands/memory.md` to document v2 `export` (`profile.json` + `memories.json`) and v1/v2 `import`

**Checkpoint**: All four user stories are independently complete.

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: Documentation alignment and full verification.

- [X] T021 [P] Update `README.md` with the 3-layer context model, `/onboard`, `required: false` optional mode, `.awd-builder/memory/profile.json`, and v2 `/memory export` & `import`
- [X] T022 [P] Update `docs/architecture.md` with `scaffold/onboarding.py`, `workflow-onboarding`, `/onboard`, `onboarding.yaml`, `profile.json`, and synthetic `require-onboarding` gate details
- [X] T023 Run full verification (`python -m unittest discover -s tests -t .` and `ruff check .`) per `specs/008-sop-onboarding-context/quickstart.md`

---

## Dependencies & Execution Order

### Phase Dependencies
- **Setup (Phase 1)**: No dependencies — start immediately.
- **Foundational (Phase 2)**: Depends on Setup (T001–T002) — blocks User Stories.
- **US1 (Phase 3, P1 🎯 MVP)**: Depends on Foundational.
- **US2 (Phase 4, P2)**: Builds on US1's `load_onboarding_gate()` and `install_onboarding_files()`.
- **US3 (Phase 5, P2)**: Validation/prompts (T015–T017) can run in parallel with US1; T018 integrates with `scaffold/onboarding.py`.
- **US4 (Phase 6, P3)**: Independent — can run in parallel with US1–US3.
- **Polish (Phase 7)**: Depends on completion of US1–US4.

### Parallel Opportunities
- T001 and T002 can run in parallel.
- T003 and T004 can run in parallel.
- T016 and T017 can run in parallel with T015.
- T019 and T020 can run in parallel.
- T021 and T022 can run in parallel before T023.

## Parallel Example: Foundational + US4
```bash
Task: "Create bundled onboarding skill in src/awd_builder/resources/skills/workflow-onboarding/SKILL.md"
Task: "Create /onboard command in src/awd_builder/resources/commands/onboard.md"
Task: "Update workflow-memory skill for v2 export/import in src/awd_builder/resources/skills/workflow-memory/SKILL.md"
Task: "Update /memory command docs in src/awd_builder/resources/commands/memory.md"
```

## Implementation Strategy

### MVP First (User Story 1 Only)
1. Complete Phase 1 (Setup) + Phase 2 (Foundational).
2. Complete Phase 3 (US1: Required SOP onboarding & sync-time gate).
3. **STOP and VALIDATE** with `python -m unittest tests.scaffold.test_onboarding tests.test_package_data`.

### Incremental Delivery
1. Setup + Foundational → core assets ready.
2. US1 → required onboarding on SOP workflows (MVP).
3. US2 → optional onboarding mode (`required: false`) + profile baseline recall policy.
4. US3 → blueprint `sop.onboarding` validation, prompt capture, and schema version evolution.
5. US4 → v2 portable export/import for profile + memories.
6. Polish → README, architecture docs, full test suite + `ruff check .`.
