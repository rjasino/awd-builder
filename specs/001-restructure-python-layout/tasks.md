---

description: "Task list for restructuring awd-builder into a standard Python layout"
---

# Tasks: Restructure Codebase to Standard Python Layout

**Input**: Design documents from `/specs/001-restructure-python-layout/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/public-interface.md, quickstart.md

**Tests**: Safety-net tests (golden output, package data, structure rules) are required by plan.md/research.md R2, R7 and are included. No existing test may be deleted or weakened; only imports and `mock.patch` targets change (research R1).

**Organization**: Grouped by user story. Because this is a refactor, US2 (behavior unchanged) is delivered first as a safety net, then US1 (the actual restructure), then US3 (contributor-facing layout/docs). Run `python -m unittest discover -s tests` after every task that moves code; commit after each green step (FR-011).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: US1 = find/change code quickly, US2 = behavior identical, US3 = familiar layout for contributors
- `data-model.md` has no constrained fields, so no field citations are required.

## Path Conventions

Single project: `src/awd_builder/`, `tests/`, `docs/`, `scripts/` at repository root.

---

## Phase 1: Setup

- [X] T001 Create feature branch `001-restructure-python-layout` from `main`
- [X] T002 Create venv and install editable: `python -m venv .venv; pip install -e .` and confirm baseline `python -m unittest discover -s tests` is green (record result in specs/001-restructure-python-layout/quickstart.md notes)
- [X] T003 [P] Capture baseline `awd-builder --help` and every subcommand `--help` into tests/fixtures/help/ for later diff (contracts/public-interface.md)
- [X] T004 [P] Fix `.gitignore`: replace `.specify`/`!.specify/memory/constitution.md` with `.specify/*`, `!.specify/memory/`, `.specify/memory/*`, `!.specify/memory/constitution.md`, and remove the `docs` ignore line so `docs/architecture.md` can be committed

---

## Phase 2: Foundational (blocking safety net for all stories)

**Purpose**: Make "no behavior change" objectively verifiable before moving any code.

- [X] T005 [US2] Add golden-output test in tests/test_golden_outputs.py that runs `sync` for every harness in `HARNESS_NAMES` on a sample plan inside a `tempfile` dir and compares the generated tree to committed fixtures in tests/fixtures/golden/
- [X] T006 [P] [US2] Generate and commit golden fixtures from the current (pre-refactor) code into tests/fixtures/golden/ (must be produced before any move)
- [X] T007 [P] [US2] Add tests/test_package_data.py asserting every template, skill, and command file (`workflow-plan.template.yaml`, `app-workflow-plan.template.yaml`, `eval-creator`, `workflow-memory`, `memory.md`) exists and loads via the constants in `src/awd_builder/lib.py`
- [X] T008 [P] [US2] Add tests/test_structure.py enforcing: no module in `src/awd_builder` over ~400 code lines, `core` imports no sibling package, no cross-module imports of underscore-prefixed names, no circular imports (data-model.md dependency rules). Mark the size/private-import checks as expected-failing until US1 completes

**Checkpoint**: Suite green with new safety-net tests; baseline captured.

---

## Phase 3: User Story 2 - Behavior stays identical for users (Priority: P1)

**Goal**: Guarantee users see no change in commands, output, files, or install experience.

**Independent Test**: Full suite + golden outputs + help snapshots match baseline after the restructure; wheel installs and both entry points run.

- [X] T009 [P] [US2] Add tests/test_help_snapshot.py comparing `build_parser()` help output (top level and each subcommand) with fixtures from T003
- [X] T010 [P] [US2] Add tests/test_entrypoints.py verifying `awd_builder.cli:main(["--help"])` exit behavior and `python -m awd_builder --help` via `subprocess` with `sys.executable` (hermetic, no network)
- [X] T011 [US2] Keep `awd_builder.cli:main` and `awd_builder.__version__` valid throughout (verify in src/awd_builder/cli/__init__.py once created in US1) and verify `scripts/install.py` still reads the version from src/awd_builder/__init__.py
- [X] T012 [US2] Build wheel (`python -m build`) and verify it contains `awd_builder/resources/{templates,skills,commands}` and installs in a fresh venv (quickstart scenario 5); run after T037

---

## Phase 4: User Story 1 - Find and change code quickly (Priority: P1) 🎯 MVP

**Goal**: Cohesive subpackages per responsibility, none over ~400 lines, no private cross-imports.

**Independent Test**: Five representative change requests each map to exactly one obvious module; structure test (T008) passes without expected-failure marks.

### core (lowest layer first)

- [X] T013 [US1] Create src/awd_builder/core/__init__.py, core/errors.py (`WorkflowError`), core/constants.py (file names, canonical dirs, harness tables, `TOOLS`, patterns, asset paths) by moving from src/awd_builder/lib.py; leave `lib.py` re-importing them
- [X] T014 [P] [US1] Create core/harnesses.py (`normalize_harness_name`, `resolve_active_harness`, `resolve_active_agents_harness`), core/state.py (`load_state`, `save_state`), core/fs.py (`load_yaml`, `write_template`, `ensure_gitignore_rules`)
- [X] T015 [US1] Create core/process.py (`find_executable`, `validate_eval_harness_installed`, `run_checked`, `run_agent`, `run_codex_eval`, `run` helper made public from `_run`); update `mock.patch("awd_builder.lib._run")` / `find_executable` targets in tests/test_lib.py and tests/test_evals.py to `awd_builder.core.process.*`

### plan

- [X] T016 [US1] Create plan/loader.py (`load_plan`), plan/validation.py (`validate_plan`, `check_folders`, `check_model`, `check_opencode_model`), plan/exclusions.py (`workflow_*`, `is_route_excluded`, `is_eval_route_excluded`, `components`, `workflow_harnesses`, `workflow_generator`) moved from lib.py; then reduce src/awd_builder/lib.py to a shim re-exporting all public names

### sync

- [X] T017 [US1] Create sync/markdown.py (`markdown_parts`, `yaml_frontmatter`, `toml_key`, `toml_value`) with public names, replacing underscore imports used by overrides.py and evals.py
- [X] T018 [P] [US1] Create sync/overrides.py (agent override validation/merge, `component_name`, `description`) from src/awd_builder/sync.py
- [X] T019 [P] [US1] Create sync/manifest.py (`digest`, `load_manifest`, `manifest_outputs`, `adopt_existing_files`)
- [X] T020 [US1] Create sync/outputs.py (`agent_output`, `command_output`, `fallback_skill`, `skill_outputs`, `is_component_excluded`, `build_outputs`)
- [X] T021 [US1] Create sync/engine.py (`ensure_canonical_layout`, `sync_workflow`); update src/awd_builder/sync.py to a shim; update `mock.patch` targets referencing `awd_builder.sync.*` in tests/test_sync.py

### scaffold and app

- [X] T022 [P] [US1] Create scaffold/prompts.py (`AGENT_FORMAT_HINTS`, `item_path`, `build_prompt`) and scaffold/memory.py (`MEMORY_AGENT_POLICY`, `install_memory_files`) from src/awd_builder/scaffold.py
- [X] T023 [US1] Create scaffold/workflow.py (`ensure_gitignore`, `copy_missing_files`, `scaffold`, `print_step`) and scaffold/app.py (app plan load/validate, speckit setup, from src/awd_builder/app.py); update patch targets (`awd_builder.scaffold.run_agent`, `awd_builder.app.run_checked`, `awd_builder.app.shutil.which`, etc.) in tests/test_scaffold_memory.py and tests/test_app.py

### evals

- [X] T024 [US1] Create evals/components.py (`load_canonical_components`, `format_*`, `snapshot_components`, `component_drift`, `generated_fallback_skill_names`)
- [X] T025 [P] [US1] Create evals/cases.py (`load_cases`, `parse_route`, `fallback_route_aliases`, patterns)
- [X] T026 [P] [US1] Create evals/report.py (`save_results`, `save_summary`, `markdown_cell`, `indented_block`, `failure_detail`)
- [X] T027 [US1] Create evals/analysis.py (prompts, `build_analysis_prompt`, `analyze_in_isolation`) and evals/runner.py (`run_eval_harness`, `eval_runtime_workspace`, `populate_eval_workspace`, `execute_routing_cases`, `resolve_eval_harness`); update `mock.patch("awd_builder.evals.*")` targets across tests/test_evals.py

### cli

- [X] T028 [US1] Create cli/main.py (`build_parser`, `main` with `WorkflowError` reporting) and cli/__init__.py re-exporting `main`, `build_parser`; keep `awd_builder.cli:main` entry point working
- [X] T029 [P] [US1] Create cli/commands/{init,sync,switch,enhance}.py holding only `register`/`run` and delegating to domain packages (fold src/awd_builder/switch.py and enhance.py logic)
- [X] T030 [P] [US1] Create cli/commands/{evals,overrides,app}.py with `register`/`run` only
- [X] T031 [US1] Convert old src/awd_builder/{lib,sync,evals,scaffold,app,overrides,switch,enhance}.py into thin re-export shims (FR-009, contracts/public-interface.md) and remove any dead code/unused imports
- [X] T032 [US1] Remove expected-failure marks in tests/test_structure.py and make it pass (size limit, no private cross-imports, `core` isolation, no cycles)

**Checkpoint**: Suite and golden tests green; structure test green.

---

## Phase 5: User Story 3 - Familiar project layout (Priority: P2)

**Goal**: A newcomer can install, test, and run from the README; tests mirror the package.

**Independent Test**: Follow README only to install, run tests, run CLI in <10 minutes.

- [X] T033 [US3] Create src/awd_builder/resources/ and move `templates/`, `skills/`, `commands/` into it with `git mv`; update asset path constants in src/awd_builder/core/constants.py
- [X] T034 [US3] Update `[tool.setuptools.package-data]` globs in pyproject.toml for `resources/templates/*.yaml`, `resources/skills/**/*.md`, `resources/commands/*.md`; update tests that read `src/awd_builder/commands/memory.md` and `skills/workflow-memory/SKILL.md` (tests/test_scaffold_memory.py) to the new paths; run T007 test and T012
- [X] T035 [P] [US3] Reorganize tests into tests/{cli,core,plan,sync,evals,scaffold}/ mirroring the package (e.g. tests/core/test_lib.py split by area), keeping every test case (count before/after must match) and adding `__init__.py` as needed for discovery
- [X] T036 [P] [US3] Write docs/architecture.md: layout, dependency rules, where to add a harness/command/eval, compatibility shims and their removal plan
- [X] T037 [US3] Update README.md with contributor setup (venv, `pip install -e .`, run tests, run CLI) and a short project-structure section linking docs/architecture.md
- [X] T038 [P] [US3] Add optional dev tooling config (`ruff`, optional `mypy`) to pyproject.toml under `[project.optional-dependencies].dev` and `[tool.ruff]` (not a runtime dependency; research R7)

---

## Phase 6: Polish & Cross-Cutting

- [X] T039 Amend `.specify/memory/constitution.md` Principle IV and Layout standard to describe packages by responsibility instead of file names; update Sync Impact Report and bump constitution version (PATCH/MINOR per Governance)
- [X] T040 Bump `__version__` in src/awd_builder/__init__.py (MINOR; shims preserve imports) and note the shim deprecation in README.md
- [X] T041 Run quickstart.md scenarios 1-6 end to end, including help diff against T003 fixtures, golden outputs, wheel build/install (T012), and the <10-minute README onboarding check
- [X] T042 Final cleanup: remove unused imports/dead code, confirm no file exceeds ~400 lines, confirm test count not reduced, run full suite

---

## Dependencies & Execution Order

- Phase 1 → Phase 2 (safety net, blocks everything) → Phase 3 tests (T009-T010) → Phase 4 → Phase 5 → Phase 6.
- Within US1 order is strict by layer: core (T013-T015) → plan (T016) → sync (T017-T021) → scaffold (T022-T023) → evals (T024-T027) → cli (T028-T031) → T032.
- T012 depends on T033-T034 (resources move). T011 depends on T028.
- T035 depends on T031 (final import paths). T039-T040 after all moves.

## Parallel Opportunities

- Setup: T003, T004.
- Foundational: T006, T007, T008 after T005 structure is agreed.
- US2: T009, T010.
- US1: T014 with T015 prep; T018 + T019; T022; T025 + T026; T029 + T030.
- US3: T035, T036, T038.

## Implementation Strategy

- **MVP**: Phases 1-2 plus US1 `core` + `plan` + `sync` (T013-T021) already removes the largest oversized modules (`lib.py`, `sync.py`); shippable as a first PR.
- **Incremental delivery**: one commit/PR step per package; run the full suite and golden tests after each; never leave the suite red.
- **Risk control**: patch targets in tests must move with the code (research R1), otherwise tests may silently stop mocking.

---

## Phase 7: Convergence

- [X] T043 Add Python 3.9-compatible type hints (and `from __future__ import annotations` where needed) to all new and modified public functions in `src/awd_builder/scaffold/interview.py`, `src/awd_builder/scaffold/scripts.py`, `src/awd_builder/sync/gates.py`, `src/awd_builder/evals/outcomes.py`, `src/awd_builder/core/trace.py`, `src/awd_builder/cli/commands/runs.py`, and `src/awd_builder/plan/validation.py` per Constitution I (partial)
- [X] T044 Build wheel (`python -m build`) and verify the distribution contains all `awd_builder/resources/` assets (including `templates/presets/*.yaml` and `skills/workflow-trace/*.md`) and installs in a fresh venv per FR-007 (partial)
- [X] T045 Add contributor environment setup (`venv`, `pip install -e ".[dev]"`, running `python -m unittest discover -s tests`) to `docs/architecture.md` so contributor onboarding remains documented per FR-010 (contradicts)
