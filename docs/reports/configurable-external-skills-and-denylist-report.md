# Execution Report: Configurable External Skills & Denylist-Driven Migration

- **Plan**: [`docs/plans/configurable-external-skills-and-denylist.md`](file:///C:/Projects/awd-builder/docs/plans/configurable-external-skills-and-denylist.md)
- **Version**: `0.2.1` → `0.3.0` ([`src/awd_builder/__init__.py`](file:///C:/Projects/awd-builder/src/awd_builder/__init__.py))
- **Status**: Completed

## Changes Made
- [`src/awd_builder/lib.py`](file:///C:/Projects/awd-builder/src/awd_builder/lib.py): Added `DEFAULT_EXTERNAL_SKILLS` and `workflow_external_skills(plan)` validation into `validate_plan`.
- [`src/awd_builder/sync.py`](file:///C:/Projects/awd-builder/src/awd_builder/sync.py): Replaced hardcoded `LEGACY_EXTERNAL_SKILL_NAMES` / `LEGACY_EXTERNAL_SKILL_PREFIXES` with `INTERNAL_FALLBACK_SKILL_PREFIXES` (`awd-agent-`, `awd-command-`) and denylist-driven `exclusions=()` filtering in `ensure_canonical_layout`.
- [`src/awd_builder/scaffold.py`](file:///C:/Projects/awd-builder/src/awd_builder/scaffold.py): Loaded `external_skills` from `workflow-plan.yaml` via `workflow_external_skills(plan)` and skipped skills matching `sync.exclude`.
- [`src/awd_builder/switch.py`](file:///C:/Projects/awd-builder/src/awd_builder/switch.py), [`src/awd_builder/enhance.py`](file:///C:/Projects/awd-builder/src/awd_builder/enhance.py), [`src/awd_builder/app.py`](file:///C:/Projects/awd-builder/src/awd_builder/app.py): Passed `sync.exclude` exclusions into `ensure_canonical_layout` (and added `sync.exclude` support to `app.py`).
- [`src/awd_builder/templates/workflow-plan.template.yaml`](file:///C:/Projects/awd-builder/src/awd_builder/templates/workflow-plan.template.yaml) & [`README.md`](file:///C:/Projects/awd-builder/README.md): Documented `sync.exclude` migration/sync behavior and `external_skills` configuration.
- [`tests/test_harness_plans.py`](file:///C:/Projects/awd-builder/tests/test_harness_plans.py) & [`tests/test_sync.py`](file:///C:/Projects/awd-builder/tests/test_sync.py): Updated legacy migration tests and added tests for denylist-driven migration and `external_skills` validation.

## Verification
- `python -m unittest discover -s tests`: **99 tests passed** (`OK`).
