# Implementation Plan: Multi-Format SOP Ingestion and Blueprint Sync

**Branch**: `003-sop-ingest-blueprint-sync` | **Date**: 2026-12-05 | **Spec**: [spec.md](spec.md)  
**Input**: Feature specification from [spec.md](spec.md)

## Summary

Smooth out the Layer 1 (`SOP`) → Layer 2 (`blueprint`) transition on top of `002-sop-first-workflow-builder`. Enable domain experts to pass existing SOP documents (`.md`, `.txt`, `.docx`, `.pdf`, images) — including multiple files at once — to generate `blueprint.yaml` (or `workflow-plan.yaml`), persist clarification answers back to Layer 1 without mutating binary sources, and reconcile subsequent SOP edits into reviewable Layer 2 diffs.

All design decisions are documented in [research.md](research.md), entities in [data-model.md](data-model.md), contracts in [contracts/](contracts/cli-contract.md), and validation scenarios in [quickstart.md](quickstart.md).

## Technical Context

**Language/Version**: Python >=3.9 (`from __future__ import annotations`, `pathlib.Path`, `zipfile`, `xml.etree.ElementTree`, `difflib`)  
**Primary Dependencies**: `PyYAML>=6.0` (zero new runtime dependencies)  
**Storage**: Version-controlled Layer 1 SOPs (`*.md`, `*.docx`, `*.pdf`, images, `*.clarifications.md`) + Layer 2 `blueprint.yaml` / `workflow-plan.yaml`  
**Testing**: Hermetic `unittest` (`tests/test_*.py`) with `tempfile` and `unittest.mock.patch`  
**Target Platform**: Cross-platform CLI (`awd_builder.cli:main`)  
**Constraints**: Zero new runtime dependencies; never mutate binary SOP files; 100% backward compatible with `workflow-plan.yaml`

## Constitution Check

| Principle | Compliance | Notes |
| --- | --- | --- |
| **I. Pythonic, Typed, Readable Code** | PASS | Python >=3.9, type hints, `pathlib.Path`, `WorkflowError` on bad/corrupt inputs. |
| **II. Test-First Quality (NON-NEGOTIABLE)** | PASS | Hermetic `unittest` tests for `.docx` XML parsing, multi-file ingestion, clarification write-back, and blueprint diffing. |
| **III. Predictable CLI Contract** | PASS | Existing `workflow-plan.yaml` and `scaffold` flags remain valid; `blueprint.yaml` resolved cleanly alongside it. |
| **IV. Maintainable Module Design** | PASS | Ingestion in `scaffold/sop_ingest.py`, drift/diff in `scaffold/blueprint_sync.py`, thin CLI in `cli/commands/blueprint.py`. |
| **V. Minimal Dependencies & Portability** | PASS | Zero new runtime dependencies; stdlib `zipfile` + `xml.etree.ElementTree` for `.docx`. |

**Post-Design Re-Check**: PASS.

## Project Structure

### Documentation (this feature)

```text
specs/003-sop-ingest-blueprint-sync/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── checklists/
│   └── requirements.md
└── contracts/
    ├── cli-contract.md
    └── plan-schema.md
```

### Source Code (repository root)

```text
src/awd_builder/
├── core/
│   └── constants.py              # BLUEPRINT_FILE, SOP_SOURCE_KINDS, multimodal capability metadata
├── plan/
│   ├── loader.py                 # resolve_plan_file() supporting blueprint.yaml -> workflow-plan.yaml
│   └── validation.py             # Validate optional sop.sources[] (path, sha256, kind)
├── scaffold/
│   ├── sop_ingest.py             # Multi-format SOP ingestion (.md/.txt, .docx via stdlib, .pdf/images)
│   ├── interview.py              # Multi-file --sop-file, clarification write-back to Layer 1
│   ├── blueprint_sync.py         # SOP drift detection, incremental Layer 2 diff & review
│   └── prompts.py                # Multimodal & incremental blueprint-update prompts
└── cli/commands/
    ├── scaffold.py               # Repeatable --sop-file, --blueprint
    └── blueprint.py              # `awd-builder blueprint sync` subcommand
```

## Implementation Phases

### Phase 1 — Plan Resolution & `sop.sources` Schema
1. Add `BLUEPRINT_FILE = "blueprint.yaml"`, `SOP_SOURCE_KINDS`, and multimodal generator capability metadata in `core/constants.py`.
2. Add `resolve_plan_file()` in `plan/loader.py` and `sop.sources` validation in `plan/validation.py`.

### Phase 2 — Multi-Format SOP Ingestion (`scaffold/sop_ingest.py`)
1. Implement text/Markdown reading, stdlib `.docx` (`zipfile` + `word/document.xml`) extraction, and `.pdf`/image safe-path referencing + SHA-256 fingerprinting.
2. Add multimodal generator warning when binary/image SOPs are used with a non-multimodal target.

### Phase 3 — Clarification Write-Back & Incremental Blueprint Sync
1. Persist resolved `open_questions` back to editable `SOP.md` or companion `<sop-stem>.clarifications.md` without modifying binary files.
2. Implement `scaffold/blueprint_sync.py` to detect `sop.sources` SHA-256 drift, propose updated Layer 2 YAML, display unified diffs, and gate approval.
3. Wire repeatable `--sop-file` and `awd-builder blueprint sync` in `cli/commands/`.
