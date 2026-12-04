# CLI Contract: Multi-Format SOP Ingestion and Blueprint Sync

**Feature**: `003-sop-ingest-blueprint-sync`  
**Date**: 2026-12-05

## 1. Multi-Format `--sop-file` on `awd-builder scaffold interview`

```text
awd-builder scaffold interview [path] --sop-file <file> [--sop-file <file> ...] [--blueprint] [--dry-run] [--approve] [--force]
```
- `--sop-file` may be repeated to supply multiple Layer 1 SOP files (`.md`, `.txt`, `.rst`, `.docx`, `.pdf`, `.png`, `.jpg`, `.jpeg`, `.webp`).
- Extracts text from `.md`/`.txt`/`.rst`/`.docx`; passes safe relative paths for `.pdf` and images for multimodal inspection.
- Warns clearly if a binary/image SOP is supplied with a generator/model lacking multimodal support.
- With `--blueprint`, writes `blueprint.yaml` instead of `workflow-plan.yaml`.

## 2. Incremental SOP → Blueprint Reconciliation (`awd-builder blueprint`)

```text
awd-builder blueprint sync [path] [--plan blueprint.yaml] [--sop-file <extra> ...] [--dry-run] [--approve]
```
- Checks `sop.sources` SHA-256 digests against disk:
  - If unchanged (and no new `--sop-file` added): prints `Blueprint is up to date with SOP sources.` and exits `0`.
  - If modified: generates a proposed Layer 2 update, prints a unified diff, and requires review/approval (`--approve` or interactive confirmation) before writing; resets `sop.blueprint_approved: false` if not yet approved.
- `awd-builder scaffold run`, `sync`, `switch`, and `evals` resolve `blueprint.yaml` automatically if present, falling back to `workflow-plan.yaml`.
