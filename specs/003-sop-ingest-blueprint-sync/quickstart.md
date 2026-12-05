# Quickstart Validation Guide: Multi-Format SOP Ingestion and Blueprint Sync

**Feature**: `003-sop-ingest-blueprint-sync`  
**Date**: 2026-12-05

## Scenario 1: Ingest `.docx` + Image SOP Without External Dependencies

1. Supply a `.docx` SOP and a `.png` flowchart via `--sop-file`.
2. Verify `.docx` text is extracted into the prompt and the `.png` relative path is referenced for multimodal inspection.
3. Verify `blueprint.yaml` records both in `sop.sources` with their `sha256` and `kind`.

## Scenario 2: Clarification Write-Back Without Mutating Binary SOPs

1. Run blueprint review on a `.pdf` SOP that surfaces an `open_questions` entry.
2. Answer the question interactively.
3. Verify the answer is written to `<sop-stem>.clarifications.md` and registered in `sop.sources`, while the original `.pdf` bytes remain untouched.

## Scenario 3: Incremental SOP Update → Blueprint Diff

1. Modify a tracked `.md` SOP file.
2. Run `awd-builder blueprint sync`.
3. Verify the tool detects the changed SHA-256, prints a unified diff of `blueprint.yaml`, and blocks `scaffold run` until the updated blueprint is approved.

## Automated Verification

```powershell
$env:PYTHONPATH="src"; python -m unittest discover -s tests
```
