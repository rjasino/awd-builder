# CLI Contracts: 3-Layer SOP Blueprint & Workflow Plan Pipeline

## 1. `awd-builder scaffold interview [path]`

- **Purpose**: Extract a domain-only SOP Blueprint into `blueprint.yaml` (from `--sop-file` sources or interactive Q&A).
- **Inputs**:
  - `path` (default `.`)
  - `--sop-file <file>` (repeatable; read-only)
  - `--name`, `--goal`, `--steps`, `--rules`, `--approvals`, `--generator`, `--harnesses`, `--model`
  - `--approve` (mark `sop.blueprint_approved: true` if no unresolved `open_questions` remain)
  - `--force` (overwrite existing `blueprint.yaml`)
  - `--dry-run` (print prompt without writing)
  - `--blueprint` (deprecated no-op; emits deprecation warning on stderr)
- **Outputs**:
  - Writes `<path>/blueprint.yaml` validated by `validate_blueprint()`.
  - Never modifies Layer 1 SOP files; stores answered `open_questions` in `blueprint.yaml` under `sop.clarifications`.
  - Next-step message directs user to review/approve `blueprint.yaml` and run `awd-builder scaffold init "<path>"`.
- **Exit Codes**: `0` on success; `2` on `WorkflowError` (validation failure, existing file without `--force`, missing SOP file).

## 2. `awd-builder blueprint sync [path]`

- **Purpose**: Detect drift between Layer 1 SOP files and `blueprint.yaml` via `sop.sources` SHA-256 hashes, and update only `blueprint.yaml`'s `sop:` section.
- **Inputs**:
  - `path` (default `.`)
  - `--plan <file>` (defaults to `blueprint.yaml`)
  - `--sop-file <file>` (repeatable additional SOP sources)
  - `--approve`
  - `--dry-run`
- **Outputs**:
  - Prints `"Blueprint is up to date with SOP sources."` if unchanged.
  - Otherwise reconciles `sop:` in `blueprint.yaml`, validates with `validate_blueprint()`, and writes `blueprint.yaml`. Never modifies SOP files or `workflow-plan.yaml`.
- **Exit Codes**: `0` on success; `2` on `WorkflowError` (missing `blueprint.yaml`, missing tracked SOP file, invalid YAML).

## 3. `awd-builder scaffold init [path]`

- **Purpose**: Initialize `workflow-plan.yaml` from an approved `blueprint.yaml` (if present or `--from-blueprint <path>`), or from a `--template` preset when no blueprint exists.
- **Inputs**:
  - `path` (default `.`)
  - `--from-blueprint <file>` (optional explicit path to blueprint)
  - `--template {general,operations,research,software}` (used when no blueprint is present)
  - `--approve` (approve an unapproved blueprint if it has no unresolved `open_questions`)
  - `--force` (overwrite existing `workflow-plan.yaml`)
  - `--dry-run` (print synthesis prompt without writing `workflow-plan.yaml`)
- **Outputs**:
  - When `blueprint.yaml` (or `--from-blueprint`) is used: verifies `sop.blueprint_approved: true` and empty `sop.open_questions`, invokes generator to synthesize `workflow-plan.yaml` (with `agents`, `skills`, `commands`, optional `scripts`/`gates`, `blueprint` provenance, and `sop_steps` references; no `sop:` block), validates with `validate_plan()`, and writes `<path>/workflow-plan.yaml`.
  - When no blueprint exists: writes starter `<path>/workflow-plan.yaml` from `PLAN_PRESETS[args.template]`.
  - Next-step message directs user to review `workflow-plan.yaml` and run `awd-builder scaffold run "<path>"`.
- **Exit Codes**: `0` on success; `2` on `WorkflowError` (unapproved blueprint, unresolved `open_questions`, existing `workflow-plan.yaml` without `--force`, invalid blueprint/plan).

## 4. `awd-builder scaffold run [path]`, `sync`, `switch`, `evals`

- **Purpose**: Generate canonical/harness files, sync, switch default harness, and run evals from `workflow-plan.yaml`.
- **Resolution**: `resolve_plan_file(target, plan_arg)` resolves `<target>/workflow-plan.yaml` by default when `plan_arg` is omitted (never auto-preferring `blueprint.yaml`).
- **Error Handling**: If `workflow-plan.yaml` is missing while `blueprint.yaml` exists, raises `WorkflowError` guiding the user to run `awd-builder scaffold init` first.
