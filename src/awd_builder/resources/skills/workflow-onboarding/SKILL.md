---
name: workflow-onboarding
description: Run workflow onboarding to establish the user's structured local profile before using SOP workflow agents or commands. Supports start, status, update, and reset.
---

# Workflow Onboarding

Use this skill as the single source of truth for onboarding in this workflow. Onboarding initializes the user's **structured local profile** (Layer 2) from the workflow's **shared onboarding schema** (Layer 1) before meaningful workflow work begins.

## Files and Ownership

- **Schema (version-controlled, Layer 1):** `.awd-builder/canonical/onboarding.yaml`
  - Contains `schema_version`, `required`, `audience`, `prerequisites`, `checklist`, and `profile_fields`.
  - Never modify this file during onboarding.
- **Local profile (gitignored, Layer 2):** `.awd-builder/memory/profile.json`
  - Private to the user on this machine. Covered by `/.awd-builder/memory/` in `.gitignore`.
  - Never store credentials, API keys, passwords, or secrets in this file.
- **Learned memory (gitignored, Layer 3):** `.awd-builder/memory/memories.json`
  - Managed via the `workflow-memory` skill.

## Profile Schema

`.awd-builder/memory/profile.json` uses UTF-8 JSON with this shape:

```json
{
  "version": 1,
  "onboarding": {
    "required": true,
    "completed": true,
    "completed_at": "UTC ISO-8601 timestamp",
    "schema_version": 1
  },
  "user": {
    "role": "User's role in this workflow",
    "preferences": {}
  },
  "context": {}
}
```

## Completion Check (Required When `required: true`)

A user is considered onboarded when **all** of the following hold:
1. `.awd-builder/memory/profile.json` exists and is valid JSON with `"version": 1`.
2. `onboarding.completed` is `true`.
3. If `.awd-builder/canonical/onboarding.yaml` exists, `onboarding.schema_version` matches its `schema_version`, and every `required: true` entry in `profile_fields` has a non-empty value in `context`.

If onboarding is incomplete:
- If `profile.json` is missing or `completed` is `false`: tell the user to run `/onboard` (or `/memory import <bundle>` if migrating their profile and memories from another machine).
- If `onboarding.schema_version` is behind `onboarding.yaml`'s `schema_version` or required fields are missing: tell the user to run `/onboard update` to answer only the newly added or missing required fields (existing answers will be preserved).

## Operations

Use `/onboard` or this skill to perform these operations:

- **`start`** (default when incomplete):
  1. Read `.awd-builder/canonical/onboarding.yaml`.
  2. Briefly summarize the workflow audience, prerequisites, fixed rules/approvals, and `checklist` items. Confirm the user acknowledges them.
  3. Ask for the user's role (`user.role`) and each field in `profile_fields` (validating `type`: `string`, `boolean`, `list`, or `choice`).
  4. Write `.awd-builder/memory/profile.json` with `onboarding.completed: true`, UTC `completed_at`, and the schema's `schema_version`.
  5. Optionally ask if the user wants to save any extra reusable preferences or conventions to `.awd-builder/memory/memories.json` (`source: "onboarding"`), following the consent rules in `workflow-memory`.
- **`status`**: Report whether onboarding is complete, the saved `schema_version` vs. current `onboarding.yaml`, and list any missing required fields without modifying files.
- **`update`**: Preserve all existing `user` and `context` answers. Prompt **only** for newly added or missing required `profile_fields` (and any new checklist items when `schema_version` increased). Update `onboarding.schema_version` and `onboarding.completed_at`.
- **`reset`**: Confirm with the user before clearing `.awd-builder/memory/profile.json` (do **not** delete `.awd-builder/memory/memories.json`), then run `start`.

## Safe File Updates

- Validate the complete JSON before writing `.awd-builder/memory/profile.json`.
- If the file is malformed or has an unsupported version, do not overwrite it silently—explain the issue and ask how to proceed.
- Never copy private profile data into canonical files, plans, evals, logs, or other version-controlled files.
