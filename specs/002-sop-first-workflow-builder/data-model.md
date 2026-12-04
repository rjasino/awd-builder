# Data Model: SOP-First Workflow Builder

**Feature**: `002-sop-first-workflow-builder`  
**Date**: 2026-12-04

## 1. `SOPSpec` (Optional `sop` section in `workflow-plan.yaml`)

Represents the domain-level Standard Operating Procedure attached to a canonical workflow plan.

| Field | Type | Required | Description & Validation |
| --- | --- | --- | --- |
| `summary` | `string` | Yes (when `sop` present) | Plain-language overview of the process and its purpose. |
| `trigger` | `string` | Yes (when `sop` present) | Person, schedule, or event that initiates the SOP. |
| `actors` | `list[string]` | No | Domain roles involved in executing or approving steps. |
| `source_file` | `string` | No | Safe relative path (no `..`, no absolute path) to an optional prose SOP document. |
| `blueprint_approved` | `boolean` | No (default `false`) | Must be `true` before SOP-driven backend generation proceeds. |
| `open_questions` | `list[string]` | No | Unresolved policy/ambiguity questions; must be empty before `blueprint_approved` can be `true`. |
| `steps` | `list[SOPStep]` | Yes (when `sop` present) | Ordered list of at least one `SOPStep`. |

## 2. `SOPStep` (Entry in `sop.steps`)

Represents a single reviewed step in the domain process.

| Field | Type | Required | Description & Validation |
| --- | --- | --- | --- |
| `id` | `string` | Yes | Unique kebab-case identifier (`NAME_PATTERN`), stable across edits. |
| `title` | `string` | Yes | Domain-readable step name. |
| `responsibility` | `string` | Yes | What this step accomplishes and who/what owns it. |
| `inputs` | `list[string]` | No | Information, documents, or signals needed by the step. |
| `decisions` | `list[string]` | No | Context-dependent judgments made in this step. |
| `outputs` | `list[string]` | No | Expected deliverables or state changes. |
| `rules` | `list[string]` | No | Fixed, invariant rules that must always be applied identically. |
| `exceptions` | `list[string]` | No | Known failure modes, missing-info paths, or escalation paths. |
| `approvals` | `list[string]` | No | Human checkpoints and who holds approval authority. |
| `examples` | `list[string]` | No | Domain-provided normal, edge, or negative examples for this step. |
| `agent_required` | `boolean` | No (default `true`) | `false` when the step is purely deterministic or human-only. |
| `mapping` | `StepMapping` | No | Proposed/accepted workflow pieces implementing this step. |
| `rationale` | `string` | No | Short explanation of why the mapped pieces fit the SOP need. |

### `StepMapping`

| Field | Type | Description & Validation |
| --- | --- | --- |
| `commands` | `list[string]` | Names of entry-point commands (must exist in plan `commands` after generation). |
| `agents` | `list[string]` | Names of agents (must exist in plan `agents` after generation). |
| `skills` | `list[string]` | Names of skills (must exist in plan `skills` after generation). |
| `scripts` | `list[string]` | Names of deterministic scripts (must exist in plan `scripts` after generation). |
| `gates` | `list[string]` | Names of gates (must exist in plan `gates` after generation). |
| `evals` | `list[string]` | IDs of outcome evaluation cases linked to this step. |

**Relationships**:
- Many-to-many between `SOPStep` and workflow pieces: a step may list multiple pieces, and a piece (e.g., a shared `skill` or `gate`) may appear in multiple steps' `mapping`.
- Bidirectional consistency: when `sop_steps` is present on a component/script/gate in `workflow-plan.yaml`, every referenced `step-id` MUST exist in `sop.steps`.

## 3. `CanonicalManifest` (`.awd-builder/canonical-manifest.json`)

Tracks ownership and content digests of canonical files under `.awd-builder/canonical/` so regeneration never silently overwrites user-authored customizations.

| Field | Type | Description |
| --- | --- | --- |
| `version` | `integer` | Schema version (`1`). |
| `files` | `dict[string, CanonicalFileRecord]` | Keyed by normalized POSIX relative path (validated safe, no `..`). |

### `CanonicalFileRecord`

| Field | Type | Description |
| --- | --- | --- |
| `sha256` | `string` | SHA-256 hex digest of the file at last generation/adoption. |
| `origin` | `enum("generated", "manual")` | Whether the file was created by guided generation or manual authoring. |
| `sop_steps` | `list[string]` | SOP step IDs linked to this file. |

**State Transitions (Regeneration)**:
1. **Unchanged**: `current_sha256 == record.sha256` → safe to update if SOP changed; no diff conflict.
2. **Customized**: `current_sha256 != record.sha256` (or `origin == "manual"`) → **Protected**. Display unified diff and skip overwriting unless explicitly confirmed.
3. **New**: Path not in manifest and not on disk → safe to write and record as `generated`.
4. **Manual Untracked**: Path not in manifest but exists on disk → treat as `manual` (protected); never overwrite silently.

## 4. `HarnessCapabilityProfile` (Data-driven table in `core/constants.py`)

Declares support levels per harness in `WORKFLOW_HARNESS_NAMES`.

| Field | Type | Description |
| --- | --- | --- |
| `harness` | `string` | Canonical harness name (`opencode`, `claude-code`, `codex`, `github-copilot`, `pi`, `cursor`, `antigravity`). |
| `agents` | `CapabilityLevel` | Support for subagent definitions. |
| `skills` | `CapabilityLevel` | Support for reusable skill packages. |
| `commands` | `CapabilityLevel` | Support for slash-command / entry-point projections. |
| `script_gates` | `CapabilityLevel` | Support for deterministic script gate execution. |
| `approval_gates` | `CapabilityLevel` | Support for human approval checkpoints. |
| `notes` | `string` | Human-readable summary of material limitations. |

**`CapabilityLevel` enum**: `native` | `instruction` (prompt-only) | `partial` | `unsupported`.

## 5. `OutcomeCase` Extensions (`evals/outcomes.yaml`)

Optional fields added to existing `evals/outcomes.yaml` case entries (backward-compatible):

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `sop_step` | `string` | No | `SOPStep.id` this case validates. |
| `case_type` | `enum("normal", "edge", "negative")` | No (default `"normal"`) | Classification of the domain scenario. |
| `expected_escalation` | `boolean` | No | Whether the workflow is expected to surface missing info / escalate rather than proceed. |
| `expected_gate_action` | `enum("allow", "block", "escalate", "pause")` | No | Expected gate outcome for gate/outcome cases. |
