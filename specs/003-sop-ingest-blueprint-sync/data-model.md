# Data Model: Multi-Format SOP Ingestion and Blueprint Sync

**Feature**: `003-sop-ingest-blueprint-sync`  
**Date**: 2026-12-05

## 1. `SOPSourceRecord` (Entry in `sop.sources` in `blueprint.yaml` / `workflow-plan.yaml`)

Tracks a Layer 1 SOP input file and its content fingerprint.

| Field | Type | Required | Description & Validation |
| --- | --- | --- | --- |
| `path` | `string` | Yes | Safe project-relative POSIX path (no `..`, no absolute path, no drive letter). |
| `sha256` | `string` | Yes | 64-character lowercase hex SHA-256 digest of the file bytes at last blueprint generation/sync. |
| `kind` | `enum("text", "docx", "pdf", "image", "clarifications")` | Yes | Detected format category of the Layer 1 source. |

## 2. `IngestedSOP` (In-memory representation produced by `scaffold/sop_ingest.py`)

| Field | Type | Description |
| --- | --- | --- |
| `sources` | `list[SOPSourceRecord]` | Ordered list of ingested Layer 1 sources. |
| `extracted_text` | `string` | Combined UTF-8 text extracted from `text`, `docx`, and `clarifications` sources. |
| `binary_refs` | `list[SOPSourceRecord]` | `pdf` and `image` sources passed by reference for multimodal generator inspection. |

## 3. `ClarificationEntry` (Persisted in Layer 1)

| Field | Type | Description |
| --- | --- | --- |
| `question` | `string` | Unresolved policy/ambiguity question surfaced during blueprint analysis. |
| `answer` | `string` | Domain expert's authoritative answer. |

**Write-Back Rules**:
- Primary source `kind == "text"` → append under `## Clarifications` in that Markdown/text file and recompute its `sha256`.
- Primary source `kind in {"docx", "pdf", "image"}` → write/append to `<sop-stem>.clarifications.md` and add/update its `SOPSourceRecord` (`kind: "clarifications"`) in `sop.sources`. Original binary bytes are never modified.

## 4. `BlueprintDriftStatus` (Result of comparing `sop.sources` against disk)

| State | Condition | Behavior |
| --- | --- | --- |
| `unchanged` | All `sop.sources` exist and match recorded `sha256` | Report blueprint is up to date; no regeneration needed. |
| `modified` | One or more `sop.sources` have changed `sha256` or new sources were supplied | Propose updated Layer 2 YAML, show unified diff, reset `sop.blueprint_approved: false` until reviewed. |
| `missing_source` | A tracked `sop.sources[].path` is missing on disk | Raise `WorkflowError` naming the missing SOP file. |

## 5. `PlanFileResolution` (`blueprint.yaml` vs `workflow-plan.yaml`)

- Default resolution order in a project directory:
  1. `blueprint.yaml` (if present, or when creating a new SOP-first project with `--blueprint` / `awd-builder blueprint`)
  2. `workflow-plan.yaml` (existing default and backward-compatible fallback)
