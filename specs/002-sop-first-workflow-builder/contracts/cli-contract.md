# CLI Contract: SOP-First Workflow Builder

**Feature**: `002-sop-first-workflow-builder`  
**Date**: 2026-12-04

All commands preserve the Constitution Principle III contract: `main(argv=None)` returns `0` on success, non-zero on failure; normal output goes to `stdout`; expected failures raise `WorkflowError` and print actionable diagnostics to `stderr`.

## 1. `awd-builder scaffold` (SOP-First & Advanced Modes)

### Existing Manual / Advanced Mode (Unchanged)
```text
awd-builder scaffold <plan.yaml> [--target <dir>] [--dry-run] [--no-sync]
```
- Continues to accept component-only `workflow-plan.yaml` files without requiring `sop:`.
- Also accepts `workflow-plan.yaml` files containing `sop:` (validates `sop` structure and `sop_steps` links).

### Guided SOP-First Mode (Extended `interview` / `--sop` flow)
```text
awd-builder scaffold --interview [--sop-file <path>] [--target <dir>] [--dry-run] [--approve]
```
- **Discovery & Clarification**:
  - Collects SOP description (from interactive prompts or `--sop-file`), plus target harness(es) and generator.
  - If the analyzed SOP has missing policy, ambiguous thresholds, or undefined approval authority, outputs targeted clarification questions and records unresolved items in `sop.open_questions`. Does **not** invent thresholds or approval roles.
- **Blueprint Review Gate**:
  - Outputs a domain-readable blueprint table/summary showing each `SOPStep` (`id`, `title`, `responsibility`, `inputs`, `outputs`, `exceptions`, `approvals`, proposed `mapping`, and `rationale`).
  - Does **not** generate canonical backend files until `sop.blueprint_approved` is `true` (via interactive confirmation or `--approve` after review).
  - With `--dry-run`, prints the blueprint and proposed file changes without writing any files or invoking external generator CLIs.
- **Non-Destructive Regeneration**:
  - When regenerating from an updated `sop:` section, checks `.awd-builder/canonical-manifest.json`.
  - For any canonical file whose current SHA-256 differs from the recorded digest (or has `origin: "manual"`), prints the unified diff to `stdout`, skips overwriting, and exits `0` with a summary of protected files (or requires explicit user confirmation).

## 2. `awd-builder sync` & `awd-builder switch`

```text
awd-builder sync [--target <dir>] [--plan <plan.yaml>] [--dry-run]
awd-builder switch <harness> [--target <dir>] [--plan <plan.yaml>]
```
- **Capability Report**:
  - Before writing/publishing target projections, prints a per-harness capability summary for all controls used by the workflow (`agents`, `skills`, `commands`, `script_gates`, `approval_gates`).
  - Explicitly labels `instruction` (prompt-only), `partial`, and `unsupported` capabilities; never labels prompt-only approvals as `enforced`.
- **Harness Switching**:
  - Regenerates target outputs from `workflow-plan.yaml` and `.awd-builder/canonical/` without modifying `sop:`, domain knowledge, `scripts`, `gates`, or `evals/outcomes.yaml`.

## 3. `awd-builder evals`

```text
awd-builder evals run [--target <dir>] [--suite routing|outcomes|all]
```
- Supports `case_type` (`normal`, `edge`, `negative`), `sop_step`, `expected_escalation`, and `expected_gate_action` in `evals/outcomes.yaml`.
- Reports per-case pass/fail, SOP step coverage, gate behavior, and missing-information escalation results.
