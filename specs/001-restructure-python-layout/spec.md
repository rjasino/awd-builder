# Feature Specification: Restructure Codebase to Standard Python Layout

**Feature Branch**: `001-restructure-python-layout`

**Created**: 2026-12-02

**Completed**: 2026-12-02

**Status**: Complete

**Input**: User description: "I want to restructure the codebase to make it more neat so it will be easy to modify and improve. The goal is to structure it as how a typical python app is being made. suggest folder structure."

## User Scenarios & Testing _(mandatory)_

### User Story 1 - Find and change code quickly (Priority: P1)

A maintainer wants to change one behavior (e.g. how a harness output is generated, or how evals are run). Today large flat modules mix many concerns (`evals.py` ~1100 lines, `sync.py` ~750, `lib.py` ~540 containing validation, plan loading, state, and exclusions). The maintainer should be able to locate the right place from the folder and file names alone.

**Why this priority**: Ease of modification is the stated goal; everything else supports it.

**Independent Test**: Pick five representative change requests (add a harness, change plan validation, change eval reporting, change a CLI option, change a scaffold template) and confirm each maps to exactly one obvious package/module without searching file contents.

**Acceptance Scenarios**:

1. **Given** the restructured codebase, **When** a maintainer looks for a concern (CLI parsing, plan validation, sync/output generation, evals, scaffolding), **Then** each lives in a clearly named package with one responsibility.
2. **Given** any single source file, **When** it is reviewed, **Then** it has one cohesive purpose and no file mixes unrelated concerns.

---

### User Story 2 - Behavior stays identical for users (Priority: P1)

Users of the `awd-builder` command must see no change: same commands, options, output, generated files, and installation experience.

**Why this priority**: A refactor that breaks users has negative value.

**Independent Test**: Run the full existing test suite and a before/after comparison of command outputs and generated files on sample plans; results must match.

**Acceptance Scenarios**:

1. **Given** the existing test suite, **When** run after the restructure, **Then** all tests pass with no behavior-related test edits (only import paths may change).
2. **Given** a sample plan, **When** `init`, `sync`, `switch`, `enhance`, `evals`, and `app` flows are run before and after, **Then** outputs are byte-identical.
3. **Given** the packaged distribution, **When** installed, **Then** `awd-builder` and `python -m awd_builder` both work and bundled templates, skills, and commands are found.

---

### User Story 3 - Familiar project layout for new contributors (Priority: P2)

A new contributor familiar with typical Python projects expects a `src/` package, separated `tests/` mirroring the package, `docs/`, `scripts/`, and clear packaging metadata, and can set up, test, and run the project from the README alone.

**Why this priority**: Lowers onboarding cost but does not affect existing behavior.

**Independent Test**: A person unfamiliar with the repo follows the README to install, run tests, and run the CLI in under 10 minutes.

**Acceptance Scenarios**:

1. **Given** a fresh clone, **When** the contributor follows the README, **Then** they can install in editable mode, run tests, and invoke the CLI.
2. **Given** the tests folder, **When** browsed, **Then** test files are organized to mirror the package structure.

---

### Edge Cases

- Existing users or scripts that import `awd_builder.lib`, `awd_builder.sync`, etc. directly: old import paths should keep working for a deprecation period, or the break must be documented.
- Package data (templates, skills, commands) must still be included in built distributions after files move.
- `scripts/install.py` reads the version from the package; it must keep working after relocation.
- Circular dependencies between modules (e.g. `overrides` and `evals` importing private helpers from `sync`) must be resolved by moving shared helpers into a shared location rather than importing private names.

## Requirements _(mandatory)_

### Functional Requirements

- **FR-001**: The codebase MUST be organized into cohesive subpackages by responsibility (command-line interface, plan/configuration handling, sync/output generation, evals, scaffolding, shared utilities/errors), each with a single clear purpose.
- **FR-002**: The command-line entry layer MUST contain only argument parsing and dispatch; business logic MUST live outside it.
- **FR-003**: Modules MUST NOT import underscore-prefixed (private) names from other modules; shared helpers MUST live in a shared module with public names.
- **FR-004**: No source module SHOULD exceed roughly 400 lines; oversized modules MUST be split along responsibility lines.
- **FR-005**: All existing CLI commands, options, outputs, exit codes, and generated files MUST remain unchanged.
- **FR-006**: The package MUST continue to expose both the `awd-builder` console command and `python -m awd_builder`.
- **FR-007**: Bundled non-code assets (templates, skills, commands) MUST remain included in built distributions and be located reliably at runtime.
- **FR-008**: Tests MUST be reorganized to mirror the package structure and MUST all pass; no test may be deleted or weakened.
- **FR-009**: Backward-compatible import paths for previously public modules MUST be preserved or their removal documented in release notes.
- **FR-010**: Project documentation (README and a short architecture/layout guide) MUST describe the folder structure, where to add new features, and how to set up, test, and run the project.
- **FR-011**: The restructure MUST be delivered in small, individually verifiable steps so the test suite passes after each step.

### Key Entities

- **Package area**: A named grouping of related code (CLI, plan, sync, evals, scaffold, shared utilities) with a defined responsibility and allowed dependencies on other areas.
- **Bundled asset**: Non-code files (YAML templates, skill and command markdown) shipped with the package.
- **Public interface**: The command-line commands/options and the importable module paths users may rely on.

## Success Criteria _(mandatory)_

### Measurable Outcomes

- **SC-001**: 100% of existing tests pass after the restructure with no behavioral test changes.
- **SC-002**: Before/after comparison of command outputs and generated files on sample plans shows zero differences.
- **SC-003**: No source file exceeds 400 lines (excluding docstrings/blank lines), down from the current largest at ~1100.
- **SC-004**: For five representative change requests, a maintainer identifies the correct file in under 1 minute each without text search.
- **SC-005**: A new contributor sets up, runs tests, and runs the CLI in under 10 minutes using only the README.
- **SC-006**: Zero circular imports and zero cross-module imports of private names.

## Suggested Folder Structure _(non-binding; to be finalized in planning)_

```text
awd-builder/
├── pyproject.toml
├── README.md
├── LICENSE
├── docs/                      # architecture + contributor guide
├── scripts/
│   └── install.py
├── src/
│   └── awd_builder/
│       ├── __init__.py        # __version__ only
│       ├── __main__.py
│       ├── cli/               # argparse + dispatch only
│       │   ├── main.py        # build_parser, main
│       │   └── commands/      # one thin module per command
│       │       ├── init.py  sync.py  switch.py  enhance.py
│       │       ├── evals.py  overrides.py  app.py
│       ├── core/              # shared, dependency-free
│       │   ├── errors.py      # WorkflowError
│       │   ├── constants.py   # harness names, canonical dirs
│       │   ├── fs.py          # yaml/file/state helpers
│       │   └── harnesses.py   # normalize/lookup
│       ├── plan/              # plan loading + validation
│       │   ├── loader.py  validation.py  exclusions.py
│       ├── sync/              # canonical -> harness outputs
│       │   ├── markdown.py  formats.py  outputs.py
│       │   ├── manifest.py  engine.py
│       ├── evals/             # eval workflow
│       │   ├── components.py  cases.py  runner.py
│       │   ├── drift.py  report.py
│       ├── scaffold/          # init/scaffolding + app bootstrap
│       │   ├── workflow.py  memory.py  app.py  speckit.py
│       └── resources/         # bundled assets
│           ├── templates/  skills/  commands/
└── tests/                     # mirrors package layout
    ├── cli/  core/  plan/  sync/  evals/  scaffold/
    └── fixtures/
```

## Assumptions

- Scope is structural only: no new features, no behavior changes, no dependency changes.
- The existing `src/` layout and setuptools packaging are kept.
- Minimum Python version stays at 3.9 per the project constitution; the `unittest` framework remains the test standard.
- Old module import paths are kept as thin compatibility re-exports for one release; removal is documented.
- The folder structure above is a proposal; exact module names may change during planning without changing this spec's requirements.
