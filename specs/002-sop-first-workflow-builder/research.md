# Phase 0 Research: SOP-First Workflow Builder

**Feature**: `002-sop-first-workflow-builder`  
**Date**: 2026-12-04  
**Status**: Complete

This document resolves the open design decisions from the initial plan against the existing `awd-builder` codebase (`src/awd_builder/`).

## Decision 1: Canonical Source of Truth for SOP & Steps

- **Decision**: Store the structured SOP metadata and reviewed workflow steps as an optional `sop:` mapping inside `workflow-plan.yaml`, with an optional `sop.source_file` relative path if the author also maintains a prose SOP document.
- **Rationale**: `workflow-plan.yaml` is already the single canonical, version-controlled plan file validated by `plan/validation.py` and consumed by `scaffold/`, `sync/`, and `evals/`. Adding an optional `sop:` section avoids introducing a second competing source of truth, keeps manual component-only plans 100% backward compatible, and ensures harness switching (`awd-builder switch` / `awd-builder sync`) reads one unified file.
- **Alternatives considered**:
  - *Separate `sop.yaml` or `SOP.md` as primary source*: Rejected because keeping two parallel files synchronized creates drift between SOP steps and component definitions.
  - *Replacing `workflow-plan.yaml` with a new format*: Rejected because it breaks existing manual workflows (violating FR-008 and Constitution Principle III).

## Decision 2: Minimal Stable SOP Step & Blueprint Model

- **Decision**: Model `sop` with `summary`, `trigger`, `actors`, `blueprint_approved` (boolean), `open_questions` (list of unresolved clarifications), and `steps` (ordered list of step objects). Each step has a stable kebab-case `id`, `title`, `responsibility`, `inputs`, `decisions`, `outputs`, `rules`, `exceptions`, `approvals`, `examples`, `mapping` (mapping `agents`, `skills`, `commands`, `scripts`, `gates`, `evals` names), `rationale`, and `agent_required` (boolean, default `true`, allowing explicitly agentless deterministic or human-only steps).
- **Rationale**: This captures every element required by FR-002, FR-004, and FR-005 (including one-to-many, many-to-one, and agentless steps) without turning `workflow-plan.yaml` into a Turing-complete workflow engine.
- **Alternatives considered**:
  - *Full BPMN/state-machine graph*: Rejected as over-engineered for AI harness projections (violates YAGNI and scope boundaries).
  - *Flat prose-only SOP field*: Rejected because step-level traceability (FR-012, SC-002) and per-step piece mapping (FR-004, FR-005) require stable step IDs.

## Decision 3: Provenance & Manual Customization Protection

- **Decision**:
  1. Record SOP provenance in `workflow-plan.yaml` via an optional `sop_steps: [<step-id>, ...]` list on entries in `agents`, `skills`, `commands`, `scripts`, and `gates` (kept in sync with `sop.steps[].mapping`).
  2. Track generated canonical file digests in `.awd-builder/canonical-manifest.json` (mirroring the existing `.awd-builder/sync-manifest.json` pattern in `sync/manifest.py`), storing `{relative_path: {"sha256": ..., "sop_steps": [...], "origin": "generated" | "manual"}}`.
- **Rationale**:
  - Keeping `sop_steps` in plan/manifest metadata rather than injecting custom frontmatter into every `.md` file prevents internal provenance from leaking into native harness formats that validate frontmatter strictly.
  - Comparing current canonical file SHA-256 against `.awd-builder/canonical-manifest.json` lets regeneration detect manual edits before writing, show a unified diff, and refuse to silently overwrite user-authored canonical files (FR-012).
- **Alternatives considered**:
  - *Embedding provenance comments in every Markdown/script file*: Rejected because comments can be stripped by users or rejected by strict harness parsers.
  - *Overwriting canonical files on `--force` only without digest tracking*: Rejected because users wouldn't see which files were manually customized vs. untouched.

## Decision 4: Data-Driven Harness Capability Matrix

- **Decision**: Replace ad-hoc harness checks (such as `PROMPT_ONLY_GATE_HARNESSES` in `sync/gates.py`) with a data-driven capability table in `core/constants.py` (or `sync/capabilities.py`) covering all 7 `WORKFLOW_HARNESS_NAMES` (`opencode`, `claude-code`, `codex`, `github-copilot`, `pi`, `cursor`, `antigravity`) across workflow capabilities: `agents`, `skills`, `commands`, `script_gates`, `approval_gates`. Each entry declares a level (`native`, `instruction`, `partial`, `unsupported`) and a human-readable note.
- **Rationale**: Directly satisfies Constitution Principle IV ("Harness-specific behavior MUST be driven by data... rather than duplicated `if harness == ...` chains") and FR-011 / SC-004 (honest pre-publication reporting without labeling prompt-only approvals as enforced).
- **Alternatives considered**:
  - *Hardcoded warning strings per command*: Rejected because it duplicates logic and misses non-gate capability differences.

## Decision 5: Guided SOP-First CLI & Review Flow

- **Decision**: Evolve `scaffold/interview.py` and `cli/commands/scaffold.py` to support an SOP-first guided flow:
  1. **Discover**: Collect SOP description (interactive Q&A or `--sop-file` / `--goal`), identify missing policy/ambiguity, and ask targeted clarification questions without inventing thresholds or approval authority.
  2. **Blueprint Preview & Review**: Render a domain-readable blueprint summary (steps, responsibilities, exceptions, checkpoints, proposed pieces, and mapping rationales) and require explicit acceptance (`blueprint_approved: true`) before generating backend canonical files. Support `--dry-run` to preview without writing.
  3. **Generate & Sync**: Generate only the needed canonical components, scripts, gates, and initial outcome eval cases, recording provenance and digests.
  4. **Regenerate safely**: When re-running generation after SOP edits, compute proposed changes; if a canonical file was manually edited, show the diff and skip overwriting unless explicitly confirmed.
- **Rationale**: Fits the existing `awd-builder scaffold` CLI contract (Constitution Principle III), requires no new runtime dependencies (Principle V), and keeps `awd-builder scaffold <plan.yaml>` working unchanged for advanced/manual plans.
- **Alternatives considered**:
  - *Building a separate web/TUI application*: Out of scope per `spec.md` Assumptions ("existing product interface").

## Decision 6: Connecting Outcome Evaluations & Run Traces to SOP Steps

- **Decision**: Add optional `sop_step` and `case_type` (`normal` | `edge` | `negative`) fields to cases in `evals/outcomes.yaml`, and optional `sop_step` to run trace events in `core/trace.py`. Extend `evals/outcomes.py` and `evals/report.py` to report SOP step coverage, gate behavior, and missing-information escalation outcomes alongside existing script/gate/outcome checks.
- **Rationale**: Reuses existing `evals/outcomes.py` and `core/trace.py` infrastructure without duplicating evaluation runners.
- **Alternatives considered**:
  - *Creating a separate SOP evaluation engine*: Rejected to avoid duplication (Constitution Principle IV).
