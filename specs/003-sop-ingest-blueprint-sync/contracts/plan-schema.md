# Schema Contract: `sop.sources` & `blueprint.yaml`

**Feature**: `003-sop-ingest-blueprint-sync`  
**Date**: 2026-12-05

## Optional `sop.sources` in `blueprint.yaml` / `workflow-plan.yaml`

```yaml
sop:
  summary: "Candidate hiring workflow."
  trigger: "New job requisition opened."
  blueprint_approved: true
  open_questions: []
  sources:
    - path: "docs/hiring-sop.pdf"
      sha256: "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
      kind: "pdf"
    - path: "docs/hiring-sop.clarifications.md"
      sha256: "8f434346648f6b96df89dda901c5176b10a6d83961dd3c1ac88b59b2dc327aa4"
      kind: "clarifications"
  steps:
    - id: "shortlisting"
      title: "Shortlisting"
      responsibility: "Screen applicants against minimum qualifications."
      mapping:
        agents: ["screener"]
        scripts: ["check-min-qualifications"]
```

**Validation Rules**:
- `sop.sources` is optional (full backward compatibility with `002` and legacy plans).
- Each entry must have:
  - `path`: safe project-relative POSIX path (no `..`, no absolute path, no drive letter).
  - `sha256`: 64-character hex digest.
  - `kind`: one of `text`, `docx`, `pdf`, `image`, `clarifications`.
