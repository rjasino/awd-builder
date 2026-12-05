# Implementation Plan: SOP-First Workflow Builder

**Branch**: `002-sop-first-workflow-builder` | **Date**: 2026-12-04 | **Spec**: [spec.md](spec.md)  
**Input**: Feature specification from [spec.md](spec.md)

## Summary

Add an SOP-first guided authoring path that lets domain experts describe a standard operating procedure (SOP) in plain domain language, answer targeted clarification questions for missing or ambiguous policies, and review/edit a readable workflow blueprint before any backend components are generated. Keep direct component authoring as the advanced path on the same canonical, version-controlled `workflow-plan.yaml` and `.awd-builder/canonical/` source. Extend harness sync with a data-driven capability matrix that reports native vs. instruction-based vs. unsupported controls honestly, and connect `evals/outcomes.yaml` and run traces to SOP steps.

All open Phase 0 design decisions are resolved in [research.md](research.md), entities and state transitions in [data-model.md](data-model.md), CLI/schema contracts in [contracts/](contracts/cli-contract.md), and end-to-end validation in [quickstart.md](quickstart.md).

## Technical Context

**Language/Version**: Python >=3.9 (`from __future__ import annotations`, `pathlib.Path`, PEP 8 / PEP 257)  
**Primary Dependencies**: `PyYAML>=6.0` (only runtime dependency; no new dependencies required)  
**Storage**: Version-controlled YAML/Markdown/JSON files (`workflow-plan.yaml`, `.awd-builder/canonical/`, `.awd-builder/canonical-manifest.json`, `evals/outcomes.yaml`)  
**Testing**: Standard `unittest` (`tests/test_*.py`), hermetic with `tempfile` and `unittest.mock.patch` (no external CLIs or network)  
**Target Platform**: Cross-platform CLI (Windows, macOS, Linux) targeting 7 harnesses (`opencode`, `claude-code`, `codex`, `github-copilot`, `pi`, `cursor`, `antigravity`)  
**Project Type**: CLI tool (`awd_builder.cli:main`)  
**Performance Goals**: Interactive blueprint preview and dry-run diffing complete locally in <1s outside external generator subprocess calls  
**Constraints**: Backward-compatible with existing component-only `workflow-plan.yaml`; idempotent file writes; never silently overwrite user-authored canonical files  
**Scale/Scope**: Single-repository workflow packages with tens of SOP steps and components

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Compliance | Notes |
| --- | --- | --- |
| **I. Pythonic, Typed, Readable Code** | PASS | Python >=3.9, type hints on new public functions, `pathlib.Path`, `WorkflowError` for expected failures. |
| **II. Test-First Quality (NON-NEGOTIABLE)** | PASS | Every new validation rule, interview/blueprint flow, manifest diff, capability report, and outcome eval extension will have hermetic `unittest` coverage before/with implementation. |
| **III. Predictable CLI Contract** | PASS | Existing subcommands/flags remain intact; `main(argv=None)` returns integer exit codes; `--dry-run` and idempotent writes preserved. |
| **IV. Maintainable Module Design** | PASS | Logic stays in `plan/`, `scaffold/`, `sync/`, `evals/`, and `core/`; `cli/` only parses args; harness capability matrix is data-driven in `core/constants.py` / `sync/capabilities.py`. |
| **V. Minimal Dependencies & Portability** | PASS | Zero new runtime dependencies; `yaml.safe_load` only; `encoding="utf-8"` and `pathlib.Path` throughout. |

**Post-Design Re-Check**: PASS — Phase 1 data model and contracts introduce no new runtime dependencies, preserve backward compatibility for existing plans, and keep all harness differences data-driven.

## Project Structure

### Documentation (this feature)

```text
specs/002-sop-first-workflow-builder/
├── spec.md                       # Feature specification
├── plan.md                       # This file (reconciled implementation plan)
├── research.md                   # Phase 0 design decisions
├── data-model.md                 # Phase 1 entity & state model
├── quickstart.md                 # End-to-end validation scenarios
├── checklists/
│   └── requirements.md           # Spec quality checklist
└── contracts/
    ├── cli-contract.md           # CLI subcommands, flags, output contracts
    └── plan-schema.md            # Backward-compatible YAML/JSON schemas
```

### Source Code (repository root)

```text
src/awd_builder/
├── core/
│   ├── constants.py              # Add HARNESS_CAPABILITIES table, CANONICAL_MANIFEST path
│   └── trace.py                  # Optional sop_step field on trace events
├── plan/
│   ├── validation.py             # Validate optional sop:, sop_steps, blueprint_approved
│   └── exclusions.py             # Accessors for sop steps & component provenance
├── scaffold/
│   ├── interview.py              # SOP-first discovery, clarification loop, blueprint formatting
│   ├── workflow.py               # Blueprint-gated generation, canonical-manifest tracking, diff guard
│   └── prompts.py                # Domain-agnostic SOP analysis & blueprint prompts
├── sync/
│   ├── capabilities.py           # Pre-publication capability report from HARNESS_CAPABILITIES
│   ├── gates.py                  # Use capability table instead of hardcoded harness sets
│   └── outputs.py                # Emit capability warnings during sync/switch
├── evals/
│   ├── outcomes.py               # Support sop_step, case_type, expected_escalation, expected_gate_action
│   └── report.py                 # Report SOP step coverage, gate behavior, escalation quality
└── cli/commands/
    ├── scaffold.py               # Expose --sop-file, --dry-run, --approve options
    ├── sync.py                   # Print capability report on sync
    └── switch.py                 # Print capability report on harness switch
```

## Implementation Phases

### Phase 1 — Backward-compatible SOP & Blueprint Model
1. Add optional `sop:` and `sop_steps` schema validation to `plan/validation.py` and accessors to `plan/exclusions.py`.
2. Enforce safe relative paths for `sop.source_file`, unique kebab-case `sop.steps[].id`, and non-empty `open_questions` guard when `blueprint_approved: true`.
3. Update `resources/templates/workflow-plan.template.yaml` with a domain-neutral example while keeping legacy component-only plans valid.

### Phase 2 — SOP-First Guided Authoring & Blueprint Review
1. Evolve `scaffold/interview.py` and `scaffold/prompts.py` to capture triggers, actors, steps, inputs, decisions, outputs, rules, exceptions, approvals, and examples in domain language.
2. Surface targeted clarification questions for missing/ambiguous policy without inventing thresholds or approval authority.
3. Render a domain-readable blueprint with mapping rationales and require explicit acceptance (`blueprint_approved: true`) before backend generation; support `--dry-run`.

### Phase 3 — Traceable Generation & Customization Protection
1. Implement `.awd-builder/canonical-manifest.json` tracking (`sha256`, `origin`, `sop_steps`) in `scaffold/workflow.py`.
2. Generate only approved/needed components, scripts, gates, and starter outcome evals, linking each to source `sop_steps`.
3. Detect manual edits on regeneration, display unified diffs, and protect user-authored canonical files from silent overwriting.

### Phase 4 — Data-Driven Harness Capability Reporting
1. Add `HARNESS_CAPABILITIES` in `core/constants.py` and `sync/capabilities.py` covering all 7 `WORKFLOW_HARNESS_NAMES`.
2. Report `native`, `instruction`, `partial`, and `unsupported` capabilities before publication in `sync` and `switch`, never labeling prompt-only approvals as enforced.

### Phase 5 — SOP-Linked Outcome Evaluations
1. Extend `evals/outcomes.py`, `evals/report.py`, and `core/trace.py` with `sop_step`, `case_type` (`normal`, `edge`, `negative`), `expected_escalation`, and `expected_gate_action`.
2. Verify all quickstart scenarios and run full `unittest` + `ruff` checks.
