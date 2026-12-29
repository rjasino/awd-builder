# Research: SOP Onboarding & Layered Context

**Feature**: `008-sop-onboarding-context`  
**Date**: 2026-12-28

## Decisions

### 1. Canonical Onboarding Schema Location
- **Decision**: Store the shared, version-controlled onboarding schema in `.awd-builder/canonical/onboarding.yaml`.
- **Rationale**: Keeps the `workflow-onboarding` skill generic and reusable while allowing SOP-specific checklists and typed `profile_fields` to evolve cleanly with `blueprint.yaml` and `schema_version` bumps.
- **Alternatives considered**:
  - Embedding onboarding fields directly inside `workflow-onboarding/SKILL.md` (rejected: makes schema evolution and version comparison brittle and mixes generic protocol with domain schema).
  - Reading `blueprint.yaml` directly at runtime in harnesses (rejected: harnesses operate on `.awd-builder/canonical/` as their source of truth, and legacy inline-SOP plans have no `blueprint.yaml`).

### 2. Local Profile Storage Location
- **Decision**: Store the user's structured local profile at `.awd-builder/memory/profile.json`.
- **Rationale**: Placing it inside `.awd-builder/memory/` automatically inherits the existing `/.awd-builder/memory/` `.gitignore` rule and groups all private, exportable user data in one directory alongside `memories.json`.
- **Alternatives considered**:
  - Separate `.awd-builder/onboarding.json` (rejected: splits user-local state across two paths and requires a new `.gitignore` rule plus extra export/import plumbing).

### 3. Enforcement Mechanism (Required vs. Optional Mode)
- **Decision**: Use policy + sync-time `require-onboarding` gate injection in `src/awd_builder/sync/gates.py` and `outputs.py`. When `sop.onboarding.required: true` (default), inject the gate on rendered `agent/*` and `command/*` while exempting `command/onboard` and `command/memory`. When `required: false`, do not inject the blocking gate; still install all four onboarding artifacts so users can run `/onboard` optionally.
- **Rationale**: Matches existing `sync/gates.py` architecture (`append_gate_instructions`), requires zero extra runtime dependencies, and keeps `/onboard` and `/memory import` usable on fresh clones.
- **Alternatives considered**:
  - Deterministic `check-onboarding` script gate in this iteration (deferred: adds runtime script boilerplate and cross-OS shell/python/node complexity before validating the core onboarding UX).

### 4. Scope of Onboarding Installation
- **Decision**: Install onboarding artifacts **only on SOP workflows** (detected via inline `plan["sop"]` or a referenced `plan["blueprint"]` file).
- **Rationale**: Non-SOP starter templates (`--template`) should remain lightweight and unblocked; SOP workflows carry domain invariants and role/context prerequisites that benefit from structured onboarding.
- **Alternatives considered**:
  - Installing onboarding on all workflows including `--template` presets (rejected by user decision).

### 5. Portable Bundle Version & Backward Compatibility
- **Decision**: Upgrade `/memory export` and `/memory import` to `format: "awd-builder-workflow-memory"`, `version: 2`, carrying both `profile` (`profile.json` object or `null`) and `memories` (`memories.json.memories` array). Keep `version: 1` (`memories` only) supported on import.
- **Rationale**: Users moving machines or clones need one command to carry both onboarding profile state and learned memories without breaking existing v1 backups.
- **Alternatives considered**:
  - Separate `/onboard export` and `/onboard import` commands (rejected: fragments portability of local user data across two commands).

### 6. Schema Evolution Strategy
- **Decision**: Automatically update `.awd-builder/canonical/onboarding.yaml` during `scaffold run` only when the incoming `schema_version` is strictly greater than the existing file's `schema_version`. Existing `.awd-builder/memory/profile.json` is never overwritten by scaffolding. During `/onboard update`, preserve all saved answers and prompt only for newly added or missing required fields.
- **Rationale**: Protects manual edits to `onboarding.yaml` at the same version while ensuring legitimate SOP updates propagate cleanly.
- **Alternatives considered**:
  - Always overwriting `onboarding.yaml` on `scaffold run` (rejected: clobbers manual canonical edits).
  - Never updating `onboarding.yaml` once created (rejected: prevents SOP schema upgrades from reaching users).
