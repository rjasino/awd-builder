---

description: "Task list for External Skills Sync & Builder Skills Registry"
---

# Tasks: External Skills Sync & Builder Skills Registry

**Input**: Design documents from `/specs/007-external-skills-sync/`

**Prerequisites**: plan.md (required), spec.md (required for user stories), research.md, data-model.md, contracts/external-skills-sync.md, quickstart.md

**Tests**: Included per repository Constitution Principle II (Test-First Quality, NON-NEGOTIABLE). All tests are hermetic using `tempfile` and `unittest.mock.patch` (no network or live `npx`).

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3, US4)
- Include exact file paths in descriptions

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Define shared constants used by external skills manifest tracking and the custom builder skills registry.

- [X] T001 Add `EXTERNAL_SKILLS_MANIFEST = Path(".awd-builder/external-skills-manifest.json")` and `CUSTOM_BUILDER_SKILLS: tuple[str, ...] = (EVAL_CREATOR_SKILL_NAME,)` (deriving `DEFAULT_EXCLUDED_ROUTES` from `CUSTOM_BUILDER_SKILLS` per `data-model.md`) in `src/awd_builder/core/constants.py`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core helpers in `src/awd_builder/sync/engine.py` that manage the external skills ownership manifest and deduplicated multi-harness target directory resolution.

**⚠️ CRITICAL**: Must complete before User Stories 1–3.

- [X] T002 Implement `_load_external_skills_manifest()` and `_save_external_skills_manifest()` validating `External Skills Ownership Manifest.version` and `External Skills Ownership Manifest.skills` (per `data-model.md`) with safe empty fallback on missing/corrupt files in `src/awd_builder/sync/engine.py`
- [X] T003 Implement `_resolve_external_skills_dirs(harnesses, generator)` returning deduplicated POSIX relative skill directories from `HARNESS_SPECS` plus `TOOLS[generator]["skills_dir"]` when different (per `data-model.md` Target Skills Directory Set) in `src/awd_builder/sync/engine.py`

**Checkpoint**: Foundation ready — user story implementation can begin.

---

## Phase 3: User Story 1 - Reinstall Missing External Skills During Sync (Priority: P1) 🎯 MVP

**Goal**: Explicitly list default external skills in all workflow plan templates/presets, install missing declared external skills across every configured harness (fetching each skill at most once per run), keep existing skills untouched, and respect `sync.exclude` and `--dry-run`.

**Independent Test**: Delete `.agents/skills/` and `.claude/skills/`, run `awd-builder sync`, verify each missing declared skill is installed into every unique target directory with at most one `npx` call per skill, and verify `--dry-run` makes zero changes.

### Tests for User Story 1

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [X] T004 [P] [US1] Add tests for multi-harness install with `.agents/skills` deduplication, idempotent re-run (keeping existing skills), `sync.exclude` skipping, and `--dry-run` reporting in `tests/sync/test_sync.py`
- [X] T005 [P] [US1] Update existing CLI sync tests to isolate `npx` calls (mock `awd_builder.sync.engine.find_executable`/`run_checked` or set `external_skills: []`) in `tests/sync/test_sync.py`
- [X] T006 [P] [US1] Update scaffold mock patch targets from `awd_builder.scaffold.workflow` to `awd_builder.sync.engine` in `tests/scaffold/test_scaffold_memory.py`
- [X] T007 [P] [US1] Add assertion verifying default template and all presets explicitly declare `external_skills` entries (`External Skills Declaration.repo`, `External Skills Declaration.skill` per `data-model.md`) in `tests/test_package_data.py`

### Implementation for User Story 1

- [X] T008 [P] [US1] Uncomment explicit `external_skills:` block (`skill-creator`, `command-creator`) and update comment to cover both `scaffold run` and `sync` in `src/awd_builder/resources/templates/workflow-plan.template.yaml`
- [X] T009 [P] [US1] Add explicit `external_skills:` block (`skill-creator`, `command-creator`) in `src/awd_builder/resources/templates/presets/operations.yaml`
- [X] T010 [P] [US1] Add explicit `external_skills:` block (`skill-creator`, `command-creator`) in `src/awd_builder/resources/templates/presets/research.yaml`
- [X] T011 [P] [US1] Add explicit `external_skills:` block (`skill-creator`, `command-creator`) in `src/awd_builder/resources/templates/presets/software.yaml`
- [X] T012 [US1] Implement install-once-then-copy logic in `ensure_external_skills()` validating destinations with `_validate_sync_destination()` (symlink/traversal safe), skipping existing directories, recording newly installed paths in `External Skills Ownership Manifest.skills` (per `data-model.md`), and supporting `dry_run=True` in `src/awd_builder/sync/engine.py`
- [X] T013 [US1] Invoke `ensure_external_skills(target, plan, harnesses=harnesses, dry_run=args.dry_run, strict=False)` for `normalized.kind == "workflow"` (skipping app plans) in `src/awd_builder/cli/commands/sync.py`
- [X] T014 [US1] Replace inline external skills install loop with `ensure_external_skills(target, plan, harnesses=harnesses, dry_run=dry_run, strict=True)` in `src/awd_builder/scaffold/workflow.py`

**Checkpoint**: User Story 1 is complete and independently testable (MVP).

---

## Phase 4: User Story 2 - Uninstall Removed External Skills Safely (Priority: P2)

**Goal**: When a previously installed external skill is removed from `external_skills`, matches explicit `sync.exclude`, or its harness is removed, uninstall only the manifest-tracked paths while never deleting unmanaged user directories.

**Independent Test**: Install an external skill through `sync`, place an unmanaged sibling skill directory, remove the declared skill from `workflow-plan.yaml`, run `sync`, and confirm only the tracked path is deleted while the unmanaged directory remains intact.

### Tests for User Story 2

- [X] T015 [US2] Add tests covering uninstall on removal from `external_skills`, uninstall on addition to `sync.exclude`, uninstall on harness removal, unmanaged directory preservation, and `--dry-run` removal reporting in `tests/sync/test_sync.py`

### Implementation for User Story 2

- [X] T016 [US2] Extend `ensure_external_skills()` with the manifest-driven uninstall pass validating each tracked path with `_validate_sync_destination()`, deleting via `shutil.rmtree` only when tracked and no longer in desired `(skill, target_dir)` set, supporting `dry_run=True` (`would remove ...`), and updating `External Skills Ownership Manifest.skills` (per `data-model.md`) in `src/awd_builder/sync/engine.py`

**Checkpoint**: User Stories 1 and 2 work independently and safely.

---

## Phase 5: User Story 3 - Graceful Degradation When Offline During Sync (Priority: P3)

**Goal**: Warn and continue syncing canonical workflow files when `npx` is missing or fails during `sync`, while preserving strict `WorkflowError` failure behavior during `scaffold run`.

**Independent Test**: Mock `find_executable("npx")` to raise `WorkflowError` (or `run_checked` to fail) during `sync` and assert a warning is emitted, failed installs are not recorded in the manifest, canonical files still sync, and exit code is `0`; verify `scaffold run` still raises `WorkflowError`.

### Tests for User Story 3

- [X] T017 [P] [US3] Add tests for `sync` warn-and-continue when `npx` is missing or fails (canonical files still synced, failed skill absent from manifest, exit code `0`) in `tests/sync/test_sync.py`
- [X] T018 [P] [US3] Add test confirming `scaffold run` raises `WorkflowError` when `strict=True` and `npx` is missing or fails in `tests/scaffold/test_scaffold_memory.py`

### Implementation for User Story 3

- [X] T019 [US3] Implement `strict: bool = False` error handling in `ensure_external_skills()` (emit warning via `get_reporter().warn(...)` and skip manifest entry when `strict=False`; re-raise `WorkflowError` when `strict=True`; always raise on symlink/path escape) in `src/awd_builder/sync/engine.py`

**Checkpoint**: User Stories 1, 2, and 3 are all independently functional.

---

## Phase 6: User Story 4 - Maintainable Custom Builder Skills Registry (Priority: P4)

**Goal**: Drive custom builder skill canonical copying, default route exclusions, and package-data checks from the single `CUSTOM_BUILDER_SKILLS` tuple while leaving runtime built-in skills and commands unchanged.

**Independent Test**: Verify `DEFAULT_EXCLUDED_ROUTES`, `scaffold` canonical copy loop, and `tests/test_package_data.py` all read from `CUSTOM_BUILDER_SKILLS`, and confirm `workflow-memory`, `/memory`, `workflow-enhance`, `/enhance`, and `workflow-trace` behavior is unchanged.

### Tests for User Story 4

- [X] T020 [P] [US4] Update bundled asset check to iterate over `CUSTOM_BUILDER_SKILLS` (asserting `RESOURCES_DIR / "skills" / name / "SKILL.md"` exists) in `tests/test_package_data.py`

### Implementation for User Story 4

- [X] T021 [US4] Update `scaffold()` in `src/awd_builder/scaffold/workflow.py` to iterate over `CUSTOM_BUILDER_SKILLS` and copy missing files from `RESOURCES_DIR / "skills" / name` to `target / CANONICAL_SKILLS / name` (preserving existing customized files)

**Checkpoint**: All 4 user stories are complete and independently verified.

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: Final verification across all affected suites and code quality checks.

- [X] T022 Run full targeted test suite from `specs/007-external-skills-sync/quickstart.md` (`.venv\Scripts\python.exe -m unittest tests/sync/test_sync.py tests/scaffold/test_scaffold_memory.py tests/plan/test_harness_plans.py tests/test_package_data.py`)
- [X] T023 Verify `git status` and `git diff` contain only scoped changes (leaving pre-existing uncommitted changes untouched)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 (Setup)**: No dependencies — start immediately.
- **Phase 2 (Foundational)**: Depends on Phase 1 (`EXTERNAL_SKILLS_MANIFEST`, `CUSTOM_BUILDER_SKILLS`).
- **Phase 3 (US1 - P1 MVP)**: Depends on Phase 2.
- **Phase 4 (US2 - P2)**: Depends on Phase 3 (`ensure_external_skills()` in `src/awd_builder/sync/engine.py`).
- **Phase 5 (US3 - P3)**: Depends on Phase 3 (`ensure_external_skills()` in `src/awd_builder/sync/engine.py`).
- **Phase 6 (US4 - P4)**: Depends only on Phase 1 (`CUSTOM_BUILDER_SKILLS`); independent of US1–US3 except for sharing `src/awd_builder/scaffold/workflow.py` with T014.
- **Phase 7 (Polish)**: Depends on all completed stories.

### Parallel Opportunities

- In **Phase 3 (US1)**: `T004`, `T005`, `T006`, `T007` (tests) and `T008`, `T009`, `T010`, `T011` (templates/presets) operate on separate files and can run in parallel.
- In **Phase 5 (US3)**: `T017` and `T018` can run in parallel.
- **Phase 6 (US4)** test `T020` can run in parallel with earlier test tasks.

### Implementation Strategy

1. **MVP First**: Complete Phase 1 → Phase 2 → Phase 3 (US1) and validate multi-harness install + template updates.
2. **Incremental Safety**: Add Phase 4 (US2 uninstall-on-removal) and Phase 5 (US3 offline warn-and-continue).
3. **Maintainability**: Complete Phase 6 (US4 `CUSTOM_BUILDER_SKILLS` registry).
4. **Final Gate**: Run Phase 7 verification command and inspect diff.
