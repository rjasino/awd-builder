# Layer 1 (SOP) → Layer 2 (Blueprint) Plan

This plan smooths out **Layer 1 (`SOP`) → Layer 2 (`blueprint`)** without breaking backward compatibility or adding heavy runtime dependencies.

---

## Target 3-Layer Separation

| Layer | Artifact(s) | Owner | Role |
| --- | --- | --- | --- |
| **Layer 1 (Domain)** | Existing SOPs (`.md`, `.txt`, `.docx`, `.pdf`, `.png`/`.jpg`) + optional `clarifications.md` | Domain expert | Source of truth for process, rules, exceptions, and approvals |
| **Layer 2 (Structure)** | `blueprint.yaml` (or `workflow-plan.yaml` for backward compatibility) | AI-proposed, human-reviewed | Structural plan (`agents`, `skills`, `commands`, `scripts`, `gates`, `sop_steps` links, `sop_sources` digests) |
| **Layer 3 (Runnable)** | `.awd-builder/canonical/` → synced harness `workflow (md)` | Generated + protected | Probabilistic prompt files + deterministic scripts/gates per harness |

---

## Phase A: Multi-Format SOP Ingestion (`scaffold/sop_ingest.py`)

Keep `PyYAML` as the only required runtime dependency by handling formats in three tiers:

1. **Text / Markdown (`.md`, `.txt`, `.rst`)**: Read directly as UTF-8 and inline into the blueprint-generation prompt.
2. **Word Documents (`.docx`)**: Extract paragraphs and tables using Python's standard library (`zipfile` + `xml.etree.ElementTree` on `word/document.xml`) — **zero new dependencies**.
3. **PDFs & Images (`.pdf`, `.png`, `.jpg`, `.jpeg`, `.webp`)**:
   - Stage/reference the files safely inside the project (or pass safe relative paths) and instruct the generator CLI (`claude-code`, `opencode`, `codex`, `antigravity`) to read/inspect them directly during `run_agent(..., write=False)` for flowcharts, scanned SOPs, and PDFs.
   - Add a pre-flight check that warns clearly if the selected generator/model is text-only and cannot inspect binary/image SOPs, rather than silently ignoring the file.
4. **Multi-file support**: Allow passing multiple `--sop-file` inputs (e.g., a main policy `.pdf` + a flowchart `.png` + an exception table `.docx`) in a single run.

---

## Phase B: Clean Boundary Between Layer 1 and Layer 2

1. **Don't duplicate SOP prose inside Layer 2 YAML**:
   - Replace heavy embedded SOP prose in `workflow-plan.yaml` with a compact `sop_sources` list (`path`, `sha256`, `kind`) plus concise step summaries (`sop.steps[].id`, `title`, `approvals`, `mapping`, `rationale`) needed for review and `sop_steps` traceability.
2. **Persist clarifications back to Layer 1**:
   - When `open_questions` are answered during review:
     - If the SOP is an editable Markdown/text file, append a `## Clarifications` section directly to that `SOP.md`.
     - If the SOP is a binary/read-only document (`.pdf`, `.docx`, `.png`), write answers to a companion `<sop-stem>.clarifications.md` and add it to `sop_sources` — never mutate the original PDF/image.
3. **Support `blueprint.yaml` alongside `workflow-plan.yaml`**:
   - Introduce a plan-file resolver (`blueprint.yaml` preferred if present, falling back to `workflow-plan.yaml`) so new SOP-first projects use the clearer `blueprint.yaml` name while existing manual workflows work unchanged.

---

## Phase C: Incremental SOP → Blueprint Diff & Re-Review

1. **Detect SOP drift**: Compare current SHA-256 of files in `sop_sources` against the digests stored in `blueprint.yaml`.
2. **Propose a Layer 2 diff**: When an SOP changes, send the **current `blueprint.yaml` + changed SOP content** to the generator and ask for an updated `blueprint.yaml` that preserves existing `id`s, `sop_steps` links, and manual component tweaks where still valid.
3. **Review before saving**: Display a unified diff of `blueprint.yaml` (just like Layer 2 → Layer 3 protects `.awd-builder/canonical/`), reset `blueprint_approved: false` until accepted, and only then allow `scaffold run` to update Layer 3.

---

## Phase D: CLI Ergonomics

- Keep `awd-builder scaffold interview --sop-file ...` working, and allow repeating `--sop-file` (or passing a folder like `--sop-dir docs/sop/`).
- Expose a clear subcommand (`awd-builder blueprint sync`) that wraps the Layer 1 → Layer 2 reconciliation engine, keeping `scaffold run` and `sync` focused on Layer 2 → Layer 3.

---

## Verification Strategy

- **Unit tests (hermetic, no external CLIs/network)**:
  - `.md` and `.docx` (in-memory generated zip XML) text extraction.
  - Multi-file `sop_sources` SHA-256 tracking and drift detection.
  - Clarification write-back (to `SOP.md` for Markdown, to `.clarifications.md` for PDF/image).
  - Mocked `run_agent` tests for binary/image prompt references and incremental `blueprint.yaml` diffing.
  - Backward compatibility tests confirming existing `workflow-plan.yaml` projects continue to work without `blueprint.yaml` or `sop_sources`.
