# Data Model: SOP Onboarding & Layered Context

**Feature**: `008-sop-onboarding-context`  
**Date**: 2026-12-28

## Entities

### 1. `sop.onboarding` (in `blueprint.yaml` or inline `plan["sop"]`)
Domain-only onboarding definition captured alongside SOP steps.

| Field | Type | Required | Default | Validation |
| --- | --- | --- | --- | --- |
| `required` | `bool` | No | `True` | Must be a boolean |
| `schema_version` | `int` | No | `1` | Positive integer (`>= 1`, not `bool`) |
| `audience` | `list[str]` | No | `[]` | Non-empty strings |
| `prerequisites` | `list[str]` | No | `[]` | Non-empty strings |
| `checklist` | `list[str]` | No | `[]` | Non-empty strings |
| `profile_fields` | `list[ProfileField]` | No | `[]` | Unique `key` across list |

### 2. `ProfileField` (element of `sop.onboarding.profile_fields`)

| Field | Type | Required | Default | Validation |
| --- | --- | --- | --- | --- |
| `key` | `str` | Yes | — | Matches `^[a-z][a-z0-9_-]*$`, unique |
| `label` | `str` | Yes | — | Non-empty string |
| `type` | `str` | No | `"string"` | One of `string`, `boolean`, `list`, `choice` |
| `required` | `bool` | No | `True` | Must be a boolean |
| `description` | `str` | No | `None` | Non-empty string if present |
| `choices` | `list[str]` | Conditional | — | Required non-empty list of non-empty strings when `type == "choice"` |

### 3. Canonical Onboarding Schema (`.awd-builder/canonical/onboarding.yaml`)
Version-controlled projection of `sop.onboarding` (or minimal default derived from `sop.summary` and `sop.actors` when an SOP lacks `sop.onboarding`). Contains the exact fields of `sop.onboarding` with normalized defaults.

### 4. Local User Profile (`.awd-builder/memory/profile.json`, gitignored)
```json
{
  "version": 1,
  "onboarding": {
    "required": true,
    "completed": false,
    "completed_at": null,
    "schema_version": 0
  },
  "user": {
    "role": null,
    "preferences": {}
  },
  "context": {}
}
```
State transitions:
- **Initialized (incomplete)**: `completed: false`, `completed_at: null`, `schema_version: 0` (created by `install_onboarding_files` if missing).
- **Completed**: `completed: true`, UTC ISO-8601 `completed_at`, `schema_version == onboarding.yaml.schema_version`, all required `profile_fields` populated in `context`.
- **Drifted**: `onboarding.yaml.schema_version > profile.onboarding.schema_version` or a required `profile_fields` key is missing in `context`. Resolved via `/onboard update` (preserves existing `user` and `context` answers).
- **Reset**: `/onboard reset` (confirmation required) resets `profile.json` back to incomplete without touching `memories.json`.

### 5. Learned Memory Entry (`.awd-builder/memory/memories.json`, gitignored)
Extends existing v1 entry with two **optional** fields:
- `category`: `preference | decision | convention | context | fact`
- `source`: `conversation | onboarding | import`

### 6. Portable Memory Bundle (v2 export/import)
```json
{
  "format": "awd-builder-workflow-memory",
  "version": 2,
  "exported_at": "UTC ISO-8601 timestamp",
  "profile": {},
  "memories": []
}
```
- `profile` may be `null` if no local `profile.json` exists during export.
- Import accepts both `version: 1` (`memories` only) and `version: 2` (`profile` + `memories`).

## Synthetic Sync-Time Gate (`require-onboarding`)
Constructed by `sync/gates.py:load_onboarding_gate(target)` when `.awd-builder/canonical/onboarding.yaml` exists and `required` is `True`:
```python
{
    "name": "require-onboarding",
    "kind": "onboarding",
    "when": "before",
    "on_fail": "block",
    "schema_version": schema_version,
    "applies_to": ["agent/*", "command/*"],
}
```
Exempt routes: `ONBOARDING_EXEMPT_ROUTES = frozenset({"command/onboard", "command/memory"})`.
