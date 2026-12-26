# Quickstart Validation Guide: External Skills Sync & Builder Skills Registry

**Feature**: `007-external-skills-sync` | **Date**: 2026-12-25

## Prerequisites

- Repository virtual environment active or invoked via `.venv\Scripts\python.exe`
- Working directory: `C:\Projects\awd-builder`

## Automated Validation (Hermetic — no network or `npx` required)

Run the affected unit test suites:

```powershell
.venv\Scripts\python.exe -m unittest tests/sync/test_sync.py tests/scaffold/test_scaffold_memory.py tests/plan/test_harness_plans.py tests/test_package_data.py
```

Expected: all tests pass with `0` failures and `0` errors.

## Scenarios Verified

1. **Multi-harness install & deduplication** — deleting `.agents/skills/` and `.claude/skills/` and running `awd-builder sync` restores declared external skills to every unique target `skills_dir` while invoking `npx` at most once per missing skill (see [contracts/external-skills-sync.md](contracts/external-skills-sync.md)).
2. **Idempotent re-run** — re-running `awd-builder sync` when all declared skills exist performs `0` `npx` calls and makes no changes.
3. **Safe uninstall-on-removal** — removing a skill from `external_skills` (or adding it to `sync.exclude` or removing a harness) deletes only paths recorded in `.awd-builder/external-skills-manifest.json` and leaves unmanaged user directories untouched (see [data-model.md](data-model.md)).
4. **Offline warn-and-continue on `sync`** — when `npx` is missing or fails during `sync`, a warning is emitted and canonical workflow files still sync successfully.
5. **Strict failure on `scaffold`** — when `npx` is missing or fails during `scaffold run`, a `WorkflowError` is raised.
6. **Dry-run safety** — `--dry-run` prints planned installs, keeps, and removals without downloading, deleting, or updating the manifest.
7. **Templates & presets** — `workflow-plan.template.yaml`, `operations.yaml`, `research.yaml`, and `software.yaml` all explicitly declare `external_skills:` and pass plan validation.
8. **`CUSTOM_BUILDER_SKILLS` registry** — `DEFAULT_EXCLUDED_ROUTES`, `scaffold` canonical copy loop, and `test_package_data.py` all derive from `CUSTOM_BUILDER_SKILLS` while runtime built-ins remain unchanged.
