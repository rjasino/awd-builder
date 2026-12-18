# Data Model: Configurable Script Runtime

**Feature**: `005-script-runtime-option`  
**Date**: 2026-12-19

## Entities & Fields

### 1. Workflow Plan (`workflow-plan.yaml`)
- `script_runtime` (optional, `str`): Plan-level default runtime for all scripts that omit `runtime`.
  - Allowed values: `"python"`, `"node"`, `"shell"`.
  - Default when omitted: `"shell"` (`DEFAULT_SCRIPT_RUNTIME`).
- `scripts` (optional, `list[ScriptDefinition]`): Deterministic script definitions.

### 2. Script Definition (`workflow-plan.yaml` -> `scripts[]`)
- `name` (required, `str`): Kebab-case identifier.
- `description` (required, `str`): Non-empty description.
- `runtime` (optional, `str`): Per-script runtime override.
  - Allowed values: `"python"`, `"node"`, `"shell"`.
  - Resolution order: `scripts[].runtime` -> `plan.script_runtime` -> `"shell"`.
- `input_schema` / `output_schema` (optional, `dict`): JSON Schema mappings.

### 3. Canonical Script Specification (`.awd-builder/canonical/scripts/<name>/spec.yaml`)
- `name` (required, `str`): Script name.
- `description` (required, `str`): Script description.
- `runtime` (required when scaffolded, `str`): Resolved runtime (`"python"`, `"node"`, or `"shell"`). If omitted in a hand-edited `spec.yaml`, `sync` treats it as `"shell"`.
- `entrypoint` (required when scaffolded, `str`): Entrypoint filename (`"run.sh"` for `shell`, `"run.py"` for `python`, `"run.js"` for `node`).

## Resolution & State Transitions

```text
workflow-plan.yaml
  ├── scripts[i].runtime present? ──yes──▶ use scripts[i].runtime
  └── no ──▶ plan.script_runtime present? ──yes──▶ use plan.script_runtime
               └── no ──▶ DEFAULT_SCRIPT_RUNTIME ("shell")
```

**Reconciliation (`enhance --scope plan`)**:
- Changing `script_runtime` or `scripts[i].runtime` changes the resolved runtime, which triggers migration of the script's entrypoint (`run.py` / `run.js` / `run.sh`) and updates `spec.yaml` (`runtime` and `entrypoint`).
