# Interface Contracts: Onboarding & Memory Commands

**Feature**: `008-sop-onboarding-context`

## `/onboard` Command Contract (Canonical Skill: `workflow-onboarding`)

Arguments: `$ARGUMENTS`

| Subcommand | Behavior | Side Effects |
| --- | --- | --- |
| *(empty)* | Runs `status`; if complete and up to date, reports status and offers `update`/`reset`; otherwise proceeds to `start` (or `update` when only new fields are missing). | Depends on branch |
| `start` | Reads `.awd-builder/canonical/onboarding.yaml`, presents audience/prerequisites/rules/checklist, collects acknowledgment + `user.role` + `profile_fields`, optionally saves reusable facts to `memories.json` (`source: "onboarding"`, with consent). | Writes `.awd-builder/memory/profile.json` (`completed: true`, current `schema_version`, UTC `completed_at`). |
| `status` | Reports completion status, saved vs. current `schema_version`, and missing required fields. | Read-only |
| `update` | Preserves all existing `user` and `context` answers; prompts only for newly added or missing required `profile_fields` (and new checklist items on version bump). | Updates `.awd-builder/memory/profile.json` (`schema_version`, `completed_at`). |
| `reset` | Asks explicit confirmation, clears `profile.json` only (leaves `memories.json` untouched), then runs `start`. | Rewrites `.awd-builder/memory/profile.json`. |

## `/memory` Export/Import Contract (Updated Skill: `workflow-memory`)

- **`/memory export <destination>`**
  - Writes a UTF-8 JSON v2 bundle (`format: "awd-builder-workflow-memory"`, `version: 2`, `exported_at`, `profile`, `memories`).
  - Sets `profile` to `null` if `.awd-builder/memory/profile.json` does not exist.
  - Supports explicit memories-only or profile-only requests.
  - Always warns that the exported file contains private user data.
- **`/memory import <source>`**
  - Accepts `version: 1` (memories only) and `version: 2` (profile + memories).
  - Merges `memories` by UUID without deleting local entries; reassigns UUID on conflicting content.
  - For `profile` (when present and non-null): restores directly if no local `profile.json` exists; otherwise displays a concise diff summary and asks whether to keep local, overwrite, or merge.
  - Reports profile status and counts of added/skipped/re-ID'd memories.

## Sync-Time Gate Contract (`require-onboarding`)

- Injected into rendered `agent/*` and `command/*` outputs when `.awd-builder/canonical/onboarding.yaml` exists with `required: true`.
- **Not** injected when `required: false` or when `onboarding.yaml` is absent.
- **Always exempt**: `command/onboard` and `command/memory`.
- **No capability warning** emitted for this synthetic gate (it is instruction-level by design).
