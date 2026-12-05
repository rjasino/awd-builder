# Phase 0 Research: Multi-Format SOP Ingestion and Blueprint Sync

**Feature**: `003-sop-ingest-blueprint-sync`  
**Date**: 2026-12-05  
**Status**: Complete

This document resolves the design decisions for smoothing Layer 1 (`SOP`) → Layer 2 (`blueprint`) in `awd-builder` while respecting Constitution Principle V (minimal runtime dependencies) and Principle III (predictable, backward-compatible CLI contract).

## Decision 1: Zero-Dependency Multi-Format SOP Ingestion

- **Decision**: Implement `scaffold/sop_ingest.py` using three format tiers:
  1. **Text / Markdown (`.md`, `.txt`, `.rst`)**: Read directly as UTF-8 (`encoding="utf-8"`).
  2. **Word Documents (`.docx`)**: Extract paragraph and table text using Python stdlib `zipfile` + `xml.etree.ElementTree` parsing `word/document.xml` — zero external dependencies.
  3. **PDF & Images (`.pdf`, `.png`, `.jpg`, `.jpeg`, `.webp`)**: Validate file readability/non-emptiness, compute SHA-256, and pass safe project-relative file references to the configured generator CLI during `run_agent(..., write=False)` so multimodal generators can inspect them directly.
- **Rationale**: Keeps `PyYAML>=6.0` as the sole runtime dependency (Constitution Principle V) while supporting the documents domain experts already have.
- **Alternatives considered**:
  - *Adding `pypdf`/`python-docx`/`pillow` runtime dependencies*: Rejected because heavy binary/document dependencies violate Constitution Principle V and complicate `pipx`/`uv tool` installs.

## Decision 2: Generator Multimodal Capability Check

- **Decision**: Add `multimodal_sop` capability metadata (`native` vs `unsupported`) to `HARNESS_CAPABILITIES` (or a generator capability lookup in `core/constants.py`) so `awd-builder` warns or fails clearly when a user supplies `.pdf` or image SOPs with a text-only generator/configuration.
- **Rationale**: Prevents silent omission of visual or PDF SOPs (FR-004).
- **Alternatives considered**:
  - *Silently skipping binary files*: Rejected because the resulting blueprint would miss critical policy from the diagram or PDF.

## Decision 3: Separating Layer 1 (`SOP`) from Layer 2 (`blueprint.yaml` / `workflow-plan.yaml`)

- **Decision**:
  - Support `BLUEPRINT_FILE = "blueprint.yaml"` as the primary Layer 2 filename, with `resolve_plan_file(target)` checking `blueprint.yaml` first and falling back to `workflow-plan.yaml` (preserving 100% backward compatibility).
  - Add an optional `sop.sources` list (`[{"path": ..., "sha256": ..., "kind": "text|docx|pdf|image|clarifications"}]`) inside Layer 2 so `blueprint.yaml` tracks Layer 1 fingerprints without duplicating full SOP prose.
- **Rationale**: Keeps Layer 1 (`SOP`) and Layer 2 (`blueprint`) cleanly separated while avoiding a breaking schema migration for `002` or legacy plans.
- **Alternatives considered**:
  - *Requiring `blueprint.yaml` and dropping `workflow-plan.yaml`*: Rejected as a breaking change (Constitution Principle III).

## Decision 4: Clarification Write-Back to Layer 1

- **Decision**: When `review_blueprint()` resolves `open_questions`:
  - If the primary SOP source is an editable text/Markdown file (`.md`, `.txt`, `.rst`), append a `## Clarifications` section with the Q&A pairs directly to that file (and update its SHA-256 in `sop.sources`).
  - If the primary SOP source is binary/read-only (`.docx`, `.pdf`, image), write the Q&A pairs to `<sop-stem>.clarifications.md` in the same folder and register it in `sop.sources` with `kind: "clarifications"`.
- **Rationale**: Original binary SOPs are never mutated (SC-002), while domain truth stays in Layer 1 rather than drifting inside Layer 2 YAML.
- **Alternatives considered**:
  - *Storing clarifications only in `blueprint.yaml`*: Rejected because Layer 1 and Layer 2 would drift when the SOP is shared or updated.

## Decision 5: Incremental SOP → Blueprint Reconciliation & Diffing

- **Decision**: Compare current SHA-256 digests of `sop.sources` on disk against the digests recorded in `blueprint.yaml` / `workflow-plan.yaml`. When any source changed (or a new `--sop-file` is added), invoke the generator in read-only mode with the **current blueprint + updated SOP inputs**, validate the proposed YAML, display a unified diff (`difflib.unified_diff`), set `sop.blueprint_approved: false`, and require explicit review/approval before overwriting Layer 2.
- **Rationale**: Mirrors the Layer 2 → Layer 3 customization protection pattern from `002` (`canonical-manifest.json`), keeping both handoffs non-destructive and reviewable.
- **Alternatives considered**:
  - *Blindly overwriting `blueprint.yaml` on SOP edits*: Rejected because maintainer customizations to component mappings would be lost.
