# Schema Contract: `workflow-plan.yaml` & Supporting Files

**Feature**: `002-sop-first-workflow-builder`  
**Date**: 2026-12-04

## 1. `workflow-plan.yaml` (Backward-Compatible Extension)

Existing top-level keys (`name`, `description`, `generator`, `harnesses`, `default_harness`, `model`, `folders`, `agents`, `skills`, `commands`, `scripts`, `gates`, `eval_exclusions`, `sync_exclusions`, `external_skills`) remain unchanged and valid without `sop`.

### Optional `sop` Section

```yaml
sop:
  summary: "Triage incoming customer refund requests against policy."
  trigger: "Customer submits a refund request."
  actors:
    - "Support Specialist"
    - "Finance Approver"
  source_file: "docs/refund-sop.md" # optional, safe relative path
  blueprint_approved: true
  open_questions: []
  steps:
    - id: "verify-eligibility"
      title: "Verify Refund Eligibility"
      responsibility: "Check order age and payment status against refund rules."
      inputs: ["order_id", "request_date"]
      decisions: []
      outputs: ["eligibility_status"]
      rules: ["Orders older than 30 days are ineligible without exception."]
      exceptions: ["Missing order_id -> request order_id from customer."]
      approvals: []
      examples: ["Order 10 days old -> eligible"]
      agent_required: false
      mapping:
        scripts: ["check-refund-window"]
        gates: ["require-eligible-order"]
      rationale: "Fixed 30-day rule is invariant and must be checked deterministically."
```

### Optional `sop_steps` on Component / Script / Gate Entries

```yaml
scripts:
  - name: "check-refund-window"
    description: "Check whether order date is within 30 days."
    runtime: "python"
    sop_steps: ["verify-eligibility"]
```

**Validation Rules**:
- All existing plans without `sop` or `sop_steps` continue to pass `validate_plan()`.
- If `sop` is present:
  - `sop.summary`, `sop.trigger`, and a non-empty `sop.steps` list are required.
  - Every step `id` must match `NAME_PATTERN` (kebab-case) and be unique within `sop.steps`.
  - `sop.source_file`, if present, must be a safe relative path (no `..`, no absolute path, no drive letter).
  - If `sop.blueprint_approved` is `true`, `sop.open_questions` must be empty.
- If `sop_steps` is present on any `agent`, `skill`, `command`, `script`, or `gate`:
  - `sop_steps` must be a list of non-empty strings.
  - When `sop` is present, every referenced step ID in `sop_steps` must exist in `sop.steps`.

## 2. `.awd-builder/canonical-manifest.json`

```json
{
  "version": 1,
  "files": {
    ".awd-builder/canonical/scripts/check-refund-window/run.py": {
      "sha256": "<64-char-hex>",
      "origin": "generated",
      "sop_steps": ["verify-eligibility"]
    }
  }
}
```

## 3. `evals/outcomes.yaml` (Optional SOP Extensions)

```yaml
cases:
  - id: "refund-missing-order-id"
    kind: "outcome"
    case_type: "negative"
    sop_step: "verify-eligibility"
    prompt: "Customer asks for a refund without providing an order ID."
    expected_escalation: true
    expected_gate_action: "block"
    expect:
      contains: ["order ID"]
```
