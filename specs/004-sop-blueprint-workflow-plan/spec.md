# Feature Specification: Separate SOP Blueprint from Workflow Plan

**Feature Branch**: `004-sop-blueprint-workflow-plan`

**Created**: 2026-12-05
**Completed**: 2026-12-05

**Status**: Complete

**Input**: User description: "read docs/plans/sop-blueprint-to-workflow-plan.md"

## User Scenarios & Testing _(mandatory)_

### User Story 1 - Extract Domain-Only SOP Blueprint Without Component Implementation (Priority: P1)

A workflow author provides external Standard Operating Procedure (SOP) documents (such as Markdown, text, Word, PDF, or images) and runs the interview command to extract a structured SOP blueprint (`blueprint.yaml`). The extracted blueprint captures the domain process—summary, triggers, actors, steps, business rules, approvals, exceptions, source hashes, and open questions—without mixing in agentic implementation components (`agents`, `skills`, `commands`, `scripts`, or `gates`). During interactive review, any answers to open questions are recorded inside `blueprint.yaml` while the original SOP files remain strictly read-only.

**Why this priority**: Separating domain knowledge from agentic workflow design is the foundational layer boundary. Without a clean, domain-only `blueprint.yaml` and read-only SOP guarantees, domain experts cannot review or approve the extracted process independently of agent architecture.

**Independent Test**: Can be fully tested by running the interview command against a sample SOP document, answering an open question during review, and verifying that `blueprint.yaml` contains only SOP domain fields, records the clarification internally, contains no `agents`/`skills`/`commands` sections, and leaves the original SOP file byte-for-byte unchanged.

**Acceptance Scenarios**:

1. **Given** an external SOP document, **When** the user runs `awd-builder scaffold interview` with SOP sources, **Then** the system writes `blueprint.yaml` containing workflow metadata and the `sop` section (`summary`, `trigger`, `actors`, `sources`, `open_questions`, `clarifications`, `steps` without component mappings), and omits `agents`, `skills`, `commands`, `scripts`, and `gates`.
2. **Given** an extracted `blueprint.yaml` with unresolved `open_questions`, **When** the user answers those questions during interactive review, **Then** the answers are stored in `blueprint.yaml` under `sop.clarifications` and the original Layer 1 SOP files are never modified.
3. **Given** a `blueprint.yaml` that accidentally contains `agents`, `skills`, or `commands` sections, **When** the system validates the blueprint, **Then** validation fails with a clear message explaining that component definitions belong in `workflow-plan.yaml`.

---

### User Story 2 - Synthesize Workflow Plan from Approved Blueprint (Priority: P1)

Once a domain expert or workflow author has reviewed and approved `blueprint.yaml`, they run `awd-builder scaffold init` to synthesize `workflow-plan.yaml`. The system checks that the blueprint is approved and has no unresolved open questions (unless explicitly approved/overridden), then translates the SOP steps into an agentic workflow structure (`agents`, `skills`, `commands`, and optional `scripts` and `gates`) in `workflow-plan.yaml` for user review before generating runnable files.

**Why this priority**: This bridges the SOP Blueprint layer and the Workflow Plan layer, giving users an explicit review checkpoint between "what the business process is" (`blueprint.yaml`) and "which agents, skills, and commands implement it" (`workflow-plan.yaml`).

**Independent Test**: Can be fully tested by providing an approved `blueprint.yaml`, running `awd-builder scaffold init` (including `--dry-run` and `--force` options), and verifying that `workflow-plan.yaml` is generated with `agents`, `skills`, and `commands` derived from the blueprint's SOP steps.

**Acceptance Scenarios**:

1. **Given** an approved `blueprint.yaml` with no unresolved `open_questions`, **When** the user runs `awd-builder scaffold init`, **Then** the system synthesizes `workflow-plan.yaml` populated with `agents`, `skills`, and `commands` (plus `scripts` and `gates` if needed) derived from `blueprint.yaml`'s SOP steps.
2. **Given** a `blueprint.yaml` that is not yet approved or has unresolved `open_questions`, **When** the user runs `awd-builder scaffold init` without an approval flag, **Then** the system blocks synthesis and guides the user to resolve open questions or explicitly approve the blueprint.
3. **Given** an existing `workflow-plan.yaml`, **When** the user runs `awd-builder scaffold init` without `--force`, **Then** the system refuses to overwrite the existing `workflow-plan.yaml` and preserves user edits; with `--force`, it overwrites it.
4. **Given** a `blueprint.yaml`, **When** the user runs `awd-builder scaffold init --dry-run`, **Then** the system previews the synthesis prompt without writing `workflow-plan.yaml`.
5. **Given** a project without `blueprint.yaml`, **When** the user runs `awd-builder scaffold init` with a template preset, **Then** the system preserves existing starter-template behavior (`general`, `operations`, `research`, `software`) and writes a starter `workflow-plan.yaml`.

---

### User Story 3 - Generate, Evaluate, and Sync Exclusively from Workflow Plan (Priority: P2)

After reviewing and optionally editing `workflow-plan.yaml`, the user runs `awd-builder scaffold run` to generate canonical workflow files and sync them to target agent harnesses. Downstream commands (`scaffold run`, `evals`, `sync`, and `switch`) consistently operate on `workflow-plan.yaml` rather than auto-preferring `blueprint.yaml`.

**Why this priority**: Ensures downstream execution, evaluation, and harness syncing have a single, unambiguous source of truth (`workflow-plan.yaml`) and never accidentally bypass the workflow plan layer.

**Independent Test**: Can be fully tested in a workspace containing both `blueprint.yaml` and `workflow-plan.yaml` by running `awd-builder scaffold run`, `sync`, `switch`, and `evals`, and confirming they read and validate `workflow-plan.yaml` rather than `blueprint.yaml`.

**Acceptance Scenarios**:

1. **Given** both `blueprint.yaml` and `workflow-plan.yaml` exist in a project, **When** the user runs `awd-builder scaffold run`, `sync`, `switch`, or `evals`, **Then** the command reads `workflow-plan.yaml` by default.
2. **Given** a `workflow-plan.yaml` missing required component definitions (`agents`, `skills`, or `commands`), **When** the user runs `awd-builder scaffold run`, **Then** validation fails with a clear error message.
3. **Given** only `blueprint.yaml` exists and `workflow-plan.yaml` has not been initialized yet, **When** the user runs `awd-builder scaffold run`, **Then** the system informs the user to run `awd-builder scaffold init` first to generate `workflow-plan.yaml`.

---

### User Story 4 - Keep Blueprint Synchronized with Read-Only SOP Sources (Priority: P2)

When an external SOP document changes, the workflow author runs `awd-builder blueprint sync` to detect source drift via stored hashes and update only `blueprint.yaml`'s `sop` section without modifying the source SOP files or overwriting `workflow-plan.yaml` directly.

**Why this priority**: Keeps the SOP Blueprint accurate over time while preserving the strict separation between SOP extraction and workflow plan synthesis.

**Independent Test**: Can be fully tested by modifying a source SOP file after initial extraction, running `awd-builder blueprint sync`, and verifying that `blueprint.yaml`'s `sop` section and source hashes are updated while the SOP file remains untouched and `workflow-plan.yaml` is not overwritten.

**Acceptance Scenarios**:

1. **Given** an existing `blueprint.yaml` and a modified source SOP file, **When** the user runs `awd-builder blueprint sync`, **Then** the system detects the hash mismatch, re-ingests the changed SOP file in read-only mode, and reconciles only the `sop` section in `blueprint.yaml`.
2. **Given** an existing `blueprint.yaml` whose source SOP files have not changed, **When** the user runs `awd-builder blueprint sync`, **Then** the system reports no drift and leaves `blueprint.yaml` unchanged.

---

### User Story 5 - Interactive Interview Without SOP Files (Priority: P3)

A user without external SOP documents runs `awd-builder scaffold interview` interactively by answering guided Q&A prompts.

**Why this priority**: Supports users who start from domain knowledge in their head rather than written SOP files, while keeping the interview-to-init flow coherent.

**Independent Test**: Can be fully tested by running `awd-builder scaffold interview` without SOP file arguments, completing the Q&A prompts, and verifying the generated artifact matches the expected layer behavior.

**Acceptance Scenarios**:

1. **Given** no external SOP files, **When** the user runs `awd-builder scaffold interview` interactively, **Then** the system writes `blueprint.yaml` first so `awd-builder scaffold init` uniformly generates `workflow-plan.yaml` in the next step.

---

### Edge Cases

- What happens when `blueprint.yaml` contains a `sop.steps` entry with legacy `mapping` (`agents`/`skills`/`commands`) fields? Validation rejects it as invalid for a blueprint and instructs the user that component mappings belong in `workflow-plan.yaml`.
- What happens when `--from-blueprint <path>` is passed to `awd-builder scaffold init` with a non-existent or malformed blueprint file? The command exits with a non-zero status and an actionable error message on stderr without creating `workflow-plan.yaml`.
- What happens when a user passes the legacy `--blueprint` flag to `awd-builder scaffold interview`? The flag is handled gracefully as a deprecated no-op (or warns clearly) while still writing `blueprint.yaml`.
- What happens when `awd-builder blueprint sync` is run in a project without `blueprint.yaml`? The command fails cleanly with guidance to run `awd-builder scaffold interview` first.

## Requirements _(mandatory)_

### Functional Requirements

- **FR-001**: `awd-builder scaffold interview` MUST write `blueprint.yaml` by default when SOP sources are provided, extracting only workflow metadata and the `sop` section (`summary`, `trigger`, `actors`, `sources`, `open_questions`, `clarifications`, `steps` without component mappings).
- **FR-002**: `blueprint.yaml` MUST NOT contain `agents`, `skills`, `commands`, `scripts`, or `gates`, nor component `mapping` fields inside `sop.steps`.
- **FR-003**: Layer 1 SOP source files MUST remain strictly read-only during ingestion, interactive clarification, and blueprint synchronization; answered `open_questions` MUST be persisted in `blueprint.yaml` under `sop.clarifications` rather than written back to SOP files.
- **FR-004**: System MUST validate `blueprint.yaml` separately from `workflow-plan.yaml`, requiring `sop` metadata and forbidding `agents`, `skills`, and `commands` in `blueprint.yaml`.
- **FR-005**: `awd-builder blueprint sync` MUST read `blueprint.yaml`, detect source drift against `sop.sources` hashes, re-ingest changed SOP files read-only, and update only `blueprint.yaml`'s `sop` section.
- **FR-006**: `awd-builder scaffold init` MUST detect `blueprint.yaml` (or accept `--from-blueprint <path>`), verify `sop.blueprint_approved` and resolved `open_questions` (or handle explicit approval), and synthesize `workflow-plan.yaml` containing `agents`, `skills`, `commands` (plus `scripts` and `gates` if needed) derived from `blueprint.yaml`'s `sop.steps`.
- **FR-007**: `awd-builder scaffold init` MUST support `--dry-run` to preview synthesis without writing `workflow-plan.yaml` and `--force` to overwrite an existing `workflow-plan.yaml`.
- **FR-008**: `workflow-plan.yaml` MUST omit the `sop` section completely and retain only lightweight provenance (such as a `blueprint` file reference and `sop_steps` references on components) so that `sop` lives exclusively in `blueprint.yaml`.
- **FR-011**: When `blueprint.yaml` is absent, `awd-builder scaffold init` MUST preserve existing `--template` starter-template behavior (`general`, `operations`, `research`, `software`) to maintain backwards compatibility for manual workflows.
- **FR-012**: Interactive `awd-builder scaffold interview` without `--sop-file` MUST also write `blueprint.yaml` first so the 3-step pipeline (`scaffold interview` → `scaffold init` → `scaffold run`) remains uniform.
- **FR-009**: `awd-builder scaffold run`, `sync`, `switch`, and `evals` MUST resolve and validate `workflow-plan.yaml` by default instead of auto-preferring `blueprint.yaml`.
- **FR-010**: CLI help text, next-step guidance messages, and user documentation (`README.md`) MUST reflect the 3-step pipeline (`scaffold interview` → `scaffold init` → `scaffold run`).

### Key Entities _(include if feature involves data)_

- **SOP Source (Layer 1)**: External domain-expert documents (Markdown, text, Word, PDF, images) treated as strictly read-only inputs.
- **SOP Blueprint (`blueprint.yaml`)**: Structured domain-facing extraction of the SOP containing workflow metadata (`name`, `generator`, `harnesses`, `model`) and the `sop` section (`summary`, `trigger`, `actors`, `sources`, `open_questions`, `clarifications`, `steps`), with no agentic component definitions.
- **Workflow Plan (`workflow-plan.yaml`)**: Agentic workflow structure derived from `blueprint.yaml` (or a starter template) containing `agents`, `skills`, `commands`, `scripts`, `gates`, `evals`, and `sync` configuration.
- **Canonical Workflow & Harness Outputs (Layer 3)**: Runnable agent, skill, command, script, and gate files generated from `workflow-plan.yaml` and synced to target agent harnesses.

## Success Criteria _(mandatory)_

### Measurable Outcomes

- **SC-001**: 100% of SOP-driven `awd-builder scaffold interview` runs produce a valid `blueprint.yaml` with zero agentic component sections (`agents`, `skills`, `commands`, `scripts`, `gates`) and zero modifications to Layer 1 SOP source files.
- **SC-002**: Users can progress through the complete 3-step pipeline (`scaffold interview` → `scaffold init` → `scaffold run`) without manual file renaming or structural edits between layers.
- **SC-003**: 100% of `scaffold run`, `sync`, `switch`, and `evals` invocations target `workflow-plan.yaml` by default even when `blueprint.yaml` is present in the same workspace.
- **SC-004**: `awd-builder blueprint sync` updates `blueprint.yaml` upon SOP source changes without altering `workflow-plan.yaml` or modifying source SOP files.

## Assumptions

- Existing projects that already have a `workflow-plan.yaml` will continue to work with `scaffold run`, `sync`, `switch`, and `evals` without needing a `blueprint.yaml`.
- The `--blueprint` flag on `awd-builder scaffold interview`, if previously used by scripts, can be retained as a deprecated no-op with a warning rather than causing an immediate CLI argument error, unless otherwise specified.
- Approval of `blueprint.yaml` before `scaffold init` can be satisfied either by `sop.blueprint_approved: true` in `blueprint.yaml` or by an explicit approval flag/prompt during `scaffold init`.
