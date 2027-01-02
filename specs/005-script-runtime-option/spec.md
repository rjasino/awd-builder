# Feature Specification: Configurable Script Runtime Defaulting to Shell

**Feature Branch**: `005-script-runtime-option`

**Created**: 2026-12-19

**Completed**: 2027-01-02

**Status**: Complete

**Input**: User description: "script should not default to python but user can choose between python, node or shell. Make that option available on workflow-plan.yaml default it to shell if no option is provided."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Default Script Runtime Is Shell (Priority: P1)

As a workflow author, when I define a script in `workflow-plan.yaml` without specifying a runtime (and without setting a plan-level script runtime option), I want the generated script and all gate/command references to default to `shell` instead of `python`, so that shell-based scripts work out of the box without extra configuration.

**Why this priority**: Changing the default from `python` to `shell` is the core behavioral change requested and affects every new or unconfigured script across scaffolding and syncing.

**Independent Test**: Can be fully tested by creating a `workflow-plan.yaml` with a script that omits the runtime field, running scaffolding and syncing, and verifying that a shell script entrypoint and shell execution command are produced.

**Acceptance Scenarios**:

1. **Given** a `workflow-plan.yaml` containing a script entry with no `runtime` field and no plan-level script runtime option, **When** the workflow is scaffolded, **Then** the generated script specification records `shell` as its runtime and creates a shell entrypoint file.
2. **Given** a scaffolded script whose specification omits `runtime` (or sets `shell`), **When** components are synced to target harnesses, **Then** any generated gate instructions reference the shell execution command rather than `python`.

---

### User Story 2 - Choose Between Python, Node, or Shell in `workflow-plan.yaml` (Priority: P1)

As a workflow author, I want to choose between `python`, `node`, or `shell` in `workflow-plan.yaml`—both as a plan-level option for all scripts and as a per-script override—so that I can standardize on one runtime for a workflow or mix runtimes when specific scripts need `python` or `node`.

**Why this priority**: Equal priority to P1 because the user explicitly requested making the `python` / `node` / `shell` choice available on `workflow-plan.yaml` alongside the `shell` default.

**Independent Test**: Can be fully tested by validating, scaffolding, and syncing `workflow-plan.yaml` files that specify `python`, `node`, or `shell` at the plan level and/or per script, confirming the matching entrypoint and invocation command are generated in each case.

**Acceptance Scenarios**:

1. **Given** a `workflow-plan.yaml` with a plan-level script runtime option set to `node` and a script with no per-script `runtime`, **When** the workflow is scaffolded and synced, **Then** the script uses `node` (with a JavaScript entrypoint and `node` invocation command).
2. **Given** a `workflow-plan.yaml` with a plan-level script runtime option set to `shell` and a specific script setting `runtime: python`, **When** the workflow is scaffolded and synced, **Then** that specific script uses `python` while other scripts without an explicit `runtime` use `shell`.
3. **Given** a `workflow-plan.yaml` generated during plan initialization or blueprint synthesis, **When** the author inspects the generated plan template or schema, **Then** the script runtime option is documented and defaults to `shell` when omitted.

---

### User Story 3 - Reject Unsupported Script Runtimes Early (Priority: P2)

As a workflow author, if I configure an unsupported script runtime value in `workflow-plan.yaml`, I want plan validation to fail immediately with a clear, actionable error listing the allowed choices (`python`, `node`, `shell`), so that typos or invalid runtimes do not silently fall back or produce broken scripts.

**Why this priority**: Early validation prevents silent misconfiguration and ensures predictable CLI behavior, though it builds on the core runtime selection stories.

**Independent Test**: Can be fully tested by passing an invalid runtime value (e.g., `ruby` or an empty string) in `workflow-plan.yaml` and verifying validation fails with a non-zero exit and an error naming the valid options.

**Acceptance Scenarios**:

1. **Given** a `workflow-plan.yaml` with an unsupported plan-level script runtime or per-script `runtime` value, **When** plan validation runs, **Then** validation fails with a clear message stating that the runtime must be one of `python`, `node`, or `shell`.

---

### Edge Cases

- What happens when a script already has an explicit `runtime: python` or `runtime: node` in an existing `workflow-plan.yaml` or canonical `spec.yaml`? Existing explicit runtimes MUST be preserved and not overwritten by the new `shell` default.
- What happens when a canonical `spec.yaml` on disk omits `runtime` during `sync`? `sync` MUST treat missing `runtime` as `shell` (consistent with `workflow-plan.yaml`) rather than `python`.
- What happens when the user passes uppercase or mixed-case runtime names (e.g., `Shell`) or non-string values? Validation MUST reject invalid/non-matching values consistently rather than silently defaulting.
- What happens when `workflow-plan.yaml` has no `scripts` section at all, with or without a plan-level script runtime option? Plan validation MUST still succeed.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST support `python`, `node`, and `shell` as the valid script runtime choices.
- **FR-002**: System MUST default script runtime to `shell` whenever no runtime option is provided at either the plan level or the script level.
- **FR-003**: System MUST allow `workflow-plan.yaml` to specify a plan-level script runtime option (`python`, `node`, or `shell`) that applies to all scripts in the plan that do not declare their own `runtime`.
- **FR-004**: System MUST allow individual entries under `scripts:` in `workflow-plan.yaml` to specify `runtime` (`python`, `node`, or `shell`), overriding any plan-level default.
- **FR-005**: System MUST generate the matching script entrypoint and specification (`run.sh` for `shell`, `run.py` for `python`, `run.js` for `node`) during scaffolding based on the resolved runtime.
- **FR-006**: System MUST generate gate and component invocation instructions during sync using the command matching the resolved runtime (`sh` for `shell`, `python` for `python`, `node` for `node`), defaulting to `shell` when `runtime` is absent.
- **FR-007**: System MUST validate both the plan-level script runtime option and per-script `runtime` values, failing with an actionable error message if any value is not one of `python`, `node`, or `shell`.
- **FR-008**: System MUST expose the script runtime option and its `shell` default in generated starter plans, plan synthesis prompts, and user-facing documentation.

### Key Entities *(include if feature involves data)*

- **Workflow Plan (`workflow-plan.yaml`)**: Top-level workflow configuration that can optionally declare a default script runtime (`python`, `node`, or `shell`) and contains the list of script definitions.
- **Script Definition**: A deterministic workflow script entry with a name, description, optional `runtime` (`python`, `node`, or `shell`), and optional input/output schemas.
- **Canonical Script Specification (`spec.yaml`)**: The persisted per-script metadata file created during scaffolding and read during sync, storing the resolved `runtime` and `entrypoint`.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of scripts defined without an explicit runtime option scaffold as `shell` scripts and sync with `shell` invocation commands.
- **SC-002**: Workflow authors can configure any of the three supported runtimes (`python`, `node`, `shell`) in `workflow-plan.yaml` at either the plan level or per-script level, with 100% of valid configurations scaffolding and syncing without manual edits.
- **SC-003**: 100% of invalid script runtime values in `workflow-plan.yaml` are caught during plan validation before any files are scaffolded or synced.
- **SC-004**: Existing workflows that explicitly declare `runtime: python` or `runtime: node` continue to pass validation, scaffold, and sync with zero regressions.

## Assumptions

- Per-script `runtime` takes precedence over the plan-level script runtime option when both are specified.
- Existing `workflow-plan.yaml` files that already specify `runtime: python` or `runtime: node` on their scripts are unaffected by changing the unspecified default from `python` to `shell`.
- Starter `shell` script entrypoints follow the existing starter script conventions (POSIX `sh` reading JSON from `stdin` and exiting `0` on pass / non-zero on fail).
