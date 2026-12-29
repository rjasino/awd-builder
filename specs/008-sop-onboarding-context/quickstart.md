# Quickstart Validation Guide: SOP Onboarding & Layered Context

**Feature**: `008-sop-onboarding-context`

## Prerequisites
- Virtual environment with editable install and dev tools:
  ```powershell
  .venv\Scripts\activate
  ```
- Python 3.12+ and `ruff` installed.

## Automated Verification
```powershell
python -m unittest discover -s tests -t .
ruff check .
```

Expected:
- All unit tests pass, including new tests in `tests/scaffold/test_onboarding.py` and updated `tests/test_package_data.py`.
- `ruff check .` reports `All checks passed!`.

## Scenario Checks

1. **Required SOP onboarding (`required: true`)**
   - Scaffold an SOP workflow with `sop.onboarding.required: true` and `schema_version: 1`.
   - Confirm `.awd-builder/canonical/onboarding.yaml`, `.awd-builder/canonical/skills/workflow-onboarding/SKILL.md`, `.awd-builder/canonical/commands/onboard.md`, and `.awd-builder/memory/profile.json` (`completed: false`) are created.
   - Confirm synced agents and commands include `require-onboarding`, while `/onboard` and `/memory` do not.
   - Confirm `.awd-builder/memory/profile.json` is ignored by git via `/.awd-builder/memory/`.

2. **Optional SOP onboarding (`required: false`)**
   - Scaffold an SOP workflow with `sop.onboarding.required: false`.
   - Confirm all four onboarding artifacts are created.
   - Confirm synced agents and commands do **not** contain `require-onboarding`.

3. **Non-SOP workflow**
   - Scaffold a workflow from a `--template` preset (no `blueprint.yaml`, no inline `sop:`).
   - Confirm none of the four onboarding artifacts are created and no `require-onboarding` gate is injected.

4. **Schema version bump**
   - Mark `profile.json` as completed at `schema_version: 1` with existing `context` values.
   - Re-run onboarding install with `schema_version: 2`.
   - Confirm `onboarding.yaml` updates to `schema_version: 2` while `profile.json` retains existing `context` answers.
