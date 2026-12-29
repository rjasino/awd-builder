---
description: Run workflow onboarding to set up your local structured profile before using SOP workflow agents or commands.
---

Manage onboarding for this workflow using the `workflow-onboarding` skill. Follow its schema validation, acknowledgment, and safe file update rules; do not bypass them or store secrets.

Arguments: `$ARGUMENTS`

Supported operations:

- `start` (default) — walk through prerequisites, rules, checklist, and required profile fields, then save `.awd-builder/memory/profile.json`.
- `status` — show whether onboarding is complete and list any missing required fields or schema version drift.
- `update` — preserve existing answers and prompt only for newly added or missing required fields after an SOP/schema update.
- `reset` — after confirmation, clear `.awd-builder/memory/profile.json` (leaving `memories.json` intact) and restart onboarding.

If `$ARGUMENTS` is empty, run `status` first: if onboarding is complete and up to date, summarize status and ask if the user wants to `update` or `reset`; otherwise proceed with `start` (or `update` when only new fields are missing).
