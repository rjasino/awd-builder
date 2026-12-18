# Research: Configurable Script Runtime Defaulting to Shell

**Feature**: `005-script-runtime-option`  
**Date**: 2026-12-19

## Research Summary

No external unknowns or ambiguities remained after inspecting the codebase and feature specification. All design decisions below are grounded in the existing `awd-builder` architecture (`core/`, `plan/`, `scaffold/`, `sync/`) and the project constitution.

### Decision 1: Plan-Level Field Name in `workflow-plan.yaml`
- **Decision**: Support an optional top-level `script_runtime` field in `workflow-plan.yaml` (accepting `python`, `node`, or `shell`) alongside the existing per-script `runtime` field under `scripts[].runtime`, with `DEFAULT_SCRIPT_RUNTIME = "shell"` when neither is provided.
- **Rationale**: `workflow-plan.yaml` already uses flat snake_case top-level keys (`model`, `generator`, `harnesses`, `scripts`, `gates`). Using `script_runtime` avoids colliding with any future top-level `runtime` concept while clearly naming its scope. Per-script `scripts[].runtime` continues to override `script_runtime` for individual scripts.
- **Alternatives considered**:
  - Top-level `runtime`: Too ambiguous in a tool that also deals with agent/eval runtimes.
  - Only per-script `runtime` with default `shell`: Would not satisfy making the option available at the `workflow-plan.yaml` plan level for all scripts.

### Decision 2: Single Source of Truth for Default Runtime & Resolution
- **Decision**: Define `DEFAULT_SCRIPT_RUNTIME = "shell"` in `src/awd_builder/core/constants.py` and a pure helper `resolve_script_runtime(script, plan=None)` (e.g., in `core/` or `plan/`) that resolves `script.get("runtime") or (plan or {}).get("script_runtime") or DEFAULT_SCRIPT_RUNTIME`.
- **Rationale**: Currently `"python"` is hardcoded as a fallback across `plan/validation.py`, `scaffold/scripts.py`, `scaffold/reconcile.py`, `scaffold/prompts.py`, and `sync/gates.py` (over 10 call sites). Centralizing `DEFAULT_SCRIPT_RUNTIME = "shell"` and a single resolution helper satisfies Constitution Principle IV (no duplicated logic) and prevents drift between scaffolding, reconciliation, and sync.
- **Alternatives considered**:
  - Updating each `"python"` literal inline across modules: High risk of missing a call site or drifting later.

### Decision 3: `sync` Behavior When `spec.yaml` Omits `runtime`
- **Decision**: In `src/awd_builder/sync/gates.py`, `_script_command()` will fall back to `DEFAULT_SCRIPT_RUNTIME` (`"shell"`) when `spec.yaml` does not specify `runtime`, and `script_entrypoint()` in `scaffold/scripts.py` will map `"shell"` -> `"run.sh"`, `"python"` -> `"run.py"`, `"node"` -> `"run.js"`, defaulting unknown/omitted to `"run.sh"`.
- **Rationale**: Keeps `sync` consistent with `scaffold` and `plan/validation` even if a user hand-edits `spec.yaml` and omits `runtime`. Existing `spec.yaml` files created previously with `runtime: python` or `runtime: node` already store `runtime` explicitly, so they remain unaffected.
- **Alternatives considered**:
  - Keeping `"python"` fallback in `sync/gates.py` only: Would violate FR-006 and cause a mismatch between `scaffold` and `sync` when `runtime` is omitted.

### Decision 4: Validation Rules & Precedence
- **Decision**: Validate top-level `script_runtime` (when present) against `SCRIPT_RUNTIMES = ("python", "node", "shell")` in `validate_plan()`, and validate each `scripts[].runtime` (when present or resolved) against `SCRIPT_RUNTIMES`. Reject `None` (explicit null), empty strings, non-strings, or mixed-case values (e.g., `"Shell"`).
- **Rationale**: Matches existing `check_scripts()` strictness and Constitution Principle III (actionable `WorkflowError` before any files are written).
- **Alternatives considered**:
  - Case-insensitive normalization: Could mask typos or diverge from exact YAML enum expectations used elsewhere in `validation.py` (`GATE_KINDS`, `HARNESS_NAMES`).
