# Feature Specification: Phase D Structural Refactors

**Feature Branch**: `006-phase-d-structural-refactors`

**Created**: 2026-12-20

**Completed**: 2027-01-02

**Status**: Complete

**Input**: User description: "reads docs/improvement-opportunities.md and assess phase d"

## Assessment of Phase D (from the backlog)

| Item | Current state | Decision |
| --- | --- | --- |
| D1 Shared component model | Components are loose dictionaries re-parsed in `sync`, `evals`, `overrides`, `enhance` | In scope (foundation) |
| D2 Harness adapters | Harness behaviour is branched by name and hand-maintained in several tables | In scope (largest; migrate one harness at a time) |
| D3 Plan normalization | App vs workflow plan is chosen by file name in three places | In scope |
| D4 Rename plan `model` to `generator_model` | Ambiguous key; eval reports already emit `generator_model` | In scope, backward compatible; depends on D3 |
| D5 Central error handling | `except WorkflowError` repeated about 7 times in CLI commands and elsewhere | In scope (independent, low risk) |
| D6 Reporter | Direct `print`; stdout redirection hack in the eval runner | In scope (independent) |
| D7 Split large scaffold modules | Backlog says only if they keep growing | Out of scope |

Suggested order: D5, D6, D1, D3, D4, D2. Each step must leave the suite and linter green.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Consistent, single-source component handling (Priority: P1)

A maintainer changes how agents, skills or commands are read. They make the change in one place, and sync, evals, overrides and enhance all pick it up.

**Why this priority**: Every other refactor builds on one shared description of components.

**Independent Test**: Add a new component attribute in one place and confirm that sync and evals both see it, with no per-command parsing changes.

**Acceptance Scenarios**:

1. **Given** a project with canonical agents, skills and commands, **When** sync and evals each load components, **Then** both receive identical component information from one shared loader.
2. **Given** an unchanged project, **When** sync runs before and after the refactor, **Then** generated outputs are byte-identical.

---

### User Story 2 - Plans are interpreted uniformly (Priority: P1)

A user runs sync, switch or enhance with an app plan or a workflow plan, however the file is named. The tool decides the plan type from its content and reads generator model, harnesses and exclusions the same way everywhere.

**Why this priority**: The file-name check can misclassify plans, and the plan `model` key is ambiguous.

**Independent Test**: Rename a plan file and run sync. The result is unchanged.

**Acceptance Scenarios**:

1. **Given** a plan under a non-default file name, **When** any command loads it, **Then** it is classified correctly.
2. **Given** an existing plan that uses `model`, **When** it is loaded, **Then** it works unchanged and is treated as `generator_model`.
3. **Given** a plan with `generator_model`, **When** it is loaded, **Then** it is honored. If both keys are present with different values, the user gets a clear error.
4. **Given** a legacy plan using `tool` or `integration`, **When** it is loaded, **Then** it behaves as before.

---

### User Story 3 - Adding or changing a harness is a one-place change (Priority: P2)

A maintainer adds support for a new coding harness by describing it once. Directory layout, hints, aliases and Spec Kit mapping all follow from that description.

**Why this priority**: Harness data is currently hand-maintained in several tables, which invites drift. It is larger and riskier, so it comes after the foundations.

**Independent Test**: Migrate one harness, then confirm its sync output is unchanged and its metadata is defined only once.

**Acceptance Scenarios**:

1. **Given** a harness description, **When** sync generates outputs, **Then** results match the pre-refactor output for that harness.
2. **Given** a harness that is not yet migrated, **When** sync runs, **Then** it keeps working, so migration can be incremental.

---

### User Story 4 - Uniform error and progress output (Priority: P2)

A user running any command sees errors in one consistent format with a non-zero exit code. Progress messages use one consistent style.

**Why this priority**: It reduces duplication and makes output testable without redirecting standard output.

**Independent Test**: Trigger a workflow error from each command and confirm the same message format and exit code.

**Acceptance Scenarios**:

1. **Given** any command fails with a workflow error, **When** the CLI exits, **Then** the message format and exit code are identical across commands.
2. **Given** the eval runner executes quietly, **When** it runs, **Then** suppressed progress output needs no global stdout redirection.
3. **Given** a normal run, **When** progress is printed, **Then** the text users see is unchanged, apart from deliberate warning/step styling.

### Edge Cases

- A plan has both `model` and `generator_model` with conflicting values.
- A plan file name is unusual or lacks the expected kind markers.
- A component has malformed front matter or duplicate names across kinds.
- A harness alias collides with another harness's alias.
- An unexpected non-workflow exception occurs. It must still surface with a traceback rather than be swallowed.
- Windows and POSIX line endings produce the same results.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The tool MUST load canonical agents, skills and commands through one shared loader used by sync, evals, overrides and enhance.
- **FR-002**: The tool MUST represent each component as a typed record with at least kind, name, source path and routes.
- **FR-003**: The tool MUST load any plan through one loader returning a normalized plan with kind, harnesses, exclusions and generator settings.
- **FR-004**: The tool MUST determine plan kind from plan content, not file name.
- **FR-005**: The tool MUST accept the legacy `model` key as `generator_model`, MUST accept `generator_model`, and MUST error clearly on conflicting values.
- **FR-006**: The tool MUST keep legacy `tool` and `integration` plan fields working, with their handling isolated in one place.
- **FR-007**: Harness directory layout, hints, aliases and Spec Kit mapping MUST derive from a single per-harness description.
- **FR-008**: Harnesses MUST be migratable one at a time, with unmigrated harnesses continuing to work.
- **FR-009**: The CLI MUST handle workflow errors in one central place, with consistent message format and exit code.
- **FR-010**: The tool MUST provide a single reporter for info, warning and step messages, usable in quiet mode without redirecting global stdout.
- **FR-011**: Generated outputs for all existing fixtures and golden tests MUST be unchanged.
- **FR-012**: Each refactor step MUST leave the full test suite and linter passing.
- **FR-013**: Architecture documentation's "Where to change things" section MUST be updated to match the new layout (backlog E3).
- **FR-014**: The Phase D checklist in `docs/improvement-opportunities.md` MUST be updated as items complete.

### Key Entities

- **Component**: An agent, skill or command: kind, name, source, routes, front matter.
- **Plan**: A normalized project plan: kind (app or workflow), harnesses, exclusions, generator settings, legacy fields.
- **Harness description**: Per-harness metadata: output directories, hints, aliases, Spec Kit mapping.
- **Reporter**: The single channel for user-facing info, warning and step messages.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of existing tests and golden outputs pass unchanged after each step.
- **SC-002**: Repeated per-command workflow-error handling blocks drop from about 7 to 1 central location.
- **SC-003**: Plan kind is decided in 1 place and no longer depends on file name.
- **SC-004**: Adding a harness requires editing 1 description instead of 4 or more tables.
- **SC-005**: Every plan that worked before the refactor (including `model`, `tool`, `integration`) still works with no user edits.
- **SC-006**: No eval or test requires global stdout redirection to silence output.

## Assumptions

- This is an internal maintainability refactor. There are no intended user-visible behaviour changes beyond consistent error and warning formatting.
- Phase A–C work is complete; D7 is excluded.
- `generator_model` is the preferred name. `model` stays supported indefinitely, with an optional deprecation notice.
- Harness migration order is chosen during planning and may span several releases.
- The public CLI flags and plan file formats do not change.
