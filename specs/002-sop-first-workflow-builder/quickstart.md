# Quickstart Validation Guide: SOP-First Workflow Builder

**Feature**: `002-sop-first-workflow-builder`  
**Date**: 2026-12-04

This guide describes the end-to-end validation scenarios for the SOP-First Workflow Builder. All scenarios run hermetically using `awd-builder` CLI commands and `unittest` suites without requiring external provider CLIs or network access.

## Prerequisites

- Python >= 3.9 with `awd-builder` installed in editable mode inside `.venv/`:
  ```powershell
  .venv\Scripts\python.exe -m pip install -e ".[dev]"
  ```

## Scenario 1: SOP-First Authoring, Clarification & Blueprint Review (US1)

1. Run guided authoring with a non-software SOP (e.g., customer refund or clinical intake) containing an ambiguous rule.
2. Verify the tool asks a targeted clarification question instead of inventing a threshold or approval role.
3. Verify the readable blueprint displays each step's responsibility, exception path, human checkpoint, proposed workflow piece(s), and mapping rationale.
4. Run with `--dry-run` or before blueprint acceptance and verify no files are written to `.awd-builder/canonical/`.
5. Accept/edit the blueprint and verify `workflow-plan.yaml` records `sop.blueprint_approved: true`.

## Scenario 2: Traceable Generation & Customization Protection (US2)

1. Generate backend components from the accepted blueprint (`awd-builder scaffold workflow-plan.yaml`).
2. Verify every generated agent, skill, command, script, and gate in `workflow-plan.yaml` and `.awd-builder/canonical-manifest.json` lists its source `sop_steps`.
3. Manually edit a generated canonical file under `.awd-builder/canonical/`.
4. Update the SOP in `workflow-plan.yaml` and re-run generation.
5. Verify the tool displays the proposed diff and preserves the manual edit without silently overwriting it.

## Scenario 3: Harness Switching & Capability Reporting (US3)

1. Sync a workflow with an approval gate and deterministic script gate to a harness with native support (e.g., `claude-code`).
2. Switch to a prompt-only gate harness (e.g., `codex` or `cursor`) via `awd-builder switch <harness>` and `awd-builder sync`.
3. Verify `sop:`, canonical components, and `evals/outcomes.yaml` are unchanged, and the pre-publication capability report explicitly flags prompt-only/unsupported controls.

## Scenario 4: Outcome Evaluation & Legacy Compatibility (US4 & Backward Compatibility)

1. Run `awd-builder evals run --suite outcomes` against `evals/outcomes.yaml` containing `normal`, `edge`, and `negative` cases with `sop_step` and `expected_escalation`.
2. Verify the report includes SOP step coverage, gate behavior, and escalation results.
3. Run `awd-builder scaffold` and `awd-builder sync` on an existing component-only `workflow-plan.yaml` (no `sop:` section) and verify it succeeds unchanged.

## Automated Test Verification

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests
.venv\Scripts\ruff.exe check src tests
```
