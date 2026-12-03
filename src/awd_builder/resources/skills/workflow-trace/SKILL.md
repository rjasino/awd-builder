---
name: workflow-trace
description: Records workflow run outcomes, script calls, and gate results to the project-local run trace (.awd-builder/runs/trace.jsonl). Use after completing, blocking, or escalating a workflow step.
---

# Workflow Run Trace

Record structured execution events in `.awd-builder/runs/trace.jsonl` so the workflow owner can track pass/block/failure rates across harnesses and models.

## Recording an event

Run:

```bash
awd-builder runs log --route <kind/name> --status <pass|blocked|fail|escalated> --harness <harness> --notes "<short summary>"
```

Valid statuses:
- `pass`: Completed normally and all gates passed.
- `blocked`: Stopped by a deterministic script or gate rule.
- `escalated`: Paused for human approval or manual review.
- `fail`: Unexpected error or failed outcome.
