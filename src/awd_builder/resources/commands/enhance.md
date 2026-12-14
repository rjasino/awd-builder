---
description: Enhance the workflow across SOP/blueprint, workflow-plan, or canonical components and sync harnesses.
---

Enhance this workflow using the `workflow-enhance` skill. Follow its scope classification (`process`, `plan`, or `component`), non-destructive incremental update rules, and customization protection; do not skip layers or overwrite unrelated files.

Request: `$ARGUMENTS`

If `$ARGUMENTS` is empty or ambiguous, ask the user what they want to add, remove, or change (a process/SOP step, an agent/skill/command/script/gate in `workflow-plan.yaml`, or an existing canonical file), then proceed.
