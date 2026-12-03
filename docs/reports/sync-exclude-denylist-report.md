# Execution Report: `sync.exclude` Denylist

- **Plan**: [`docs/plans/sync-exclude-denylist.md`](file:///C:/Projects/awd-builder/docs/plans/sync-exclude-denylist.md)
- **Version**: `0.2.0` → `0.2.1` ([`src/awd_builder/__init__.py`](file:///C:/Projects/awd-builder/src/awd_builder/__init__.py))
- **Status**: Completed

## Changes Made
- [`src/awd_builder/lib.py`](file:///C:/Projects/awd-builder/src/awd_builder/lib.py): Generalized route-exclusion validation (`workflow_route_exclusions`, `is_route_excluded`), added `workflow_sync_exclusions(plan)`, and integrated it into `validate_plan`.
- [`src/awd_builder/sync.py`](file:///C:/Projects/awd-builder/src/awd_builder/sync.py): Added `exclusions=()` filtering to `build_outputs`, `sync_workflow`, `_skill_outputs`, and `run` so matching `agent/*`, `skill/*`, and `command/*` routes (including wildcards and skill subdirectories) are skipped before overrides or fallback warnings.
- [`src/awd_builder/scaffold.py`](file:///C:/Projects/awd-builder/src/awd_builder/scaffold.py), [`src/awd_builder/enhance.py`](file:///C:/Projects/awd-builder/src/awd_builder/enhance.py), [`src/awd_builder/switch.py`](file:///C:/Projects/awd-builder/src/awd_builder/switch.py): Propagated `workflow_sync_exclusions(plan)` to sync calls.
- [`src/awd_builder/templates/workflow-plan.template.yaml`](file:///C:/Projects/awd-builder/src/awd_builder/templates/workflow-plan.template.yaml) & [`README.md`](file:///C:/Projects/awd-builder/README.md): Added `sync.exclude` template defaults and CLI documentation.
- [`tests/test_harness_plans.py`](file:///C:/Projects/awd-builder/tests/test_harness_plans.py) & [`tests/test_sync.py`](file:///C:/Projects/awd-builder/tests/test_sync.py): Added unit tests for `sync.exclude` validation, wildcard filtering, `--dry-run`, `--reset`, and `switch`.

## Verification
- `python -m unittest discover -s tests`: **96 tests passed** (`OK`).
