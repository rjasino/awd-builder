# Bug Fix: Phase C — Safety and Robustness (`scaffold` & `app`)

- **Slug**: phase-c-safety-robustness
- **Fixed**: 2026-12-20T03:00:00+08:00
- **Assessment**: ./assessment.md
- **Status**: applied

## Summary

Implemented the C1–C3 safety and robustness fixes from Phase C: added an in-place filesystem snapshot/diff guard around write-enabled `run_agent` calls in `scaffold()`, gated automatic `uv` installation behind `--install-uv`, and hardened `supported_integrations()` to accept both Unicode/ASCII table borders and raise `WorkflowError` when zero rows parse.

## Changes

| File | Change | Notes |
|------|--------|-------|
| `src/awd_builder/scaffold/workflow.py` | modified | Added `_file_digest`, `_snapshot_tree`, `_unexpected_tree_changes`, and `_run_guarded_agent`; wrapped both component and script `run_agent(..., write=True)` calls. |
| `src/awd_builder/scaffold/app.py` | modified | Added `install_uv=False` keyword arg to `ensure_tools()` and `scaffold_app()`; broadened `INTEGRATION_ROW` to `[│|]`; raised `WorkflowError` in `supported_integrations()` when no integrations parse. |
| `src/awd_builder/cli/commands/app.py` | modified | Added `--install-uv` flag to `awd-builder app run` and forwarded `args.install_uv` to `scaffold_app()`. |
| `tests/scaffold/test_workflow_safety.py` | added | Added 5 tests covering allowed writes and unexpected create/modify/delete in component and script generation. |
| `tests/scaffold/test_app.py` | modified | Added 5 tests covering `--install-uv` gating, `--dry-run` behavior when `uv` is missing, Unicode/ASCII table parsing, and zero-row parse failure. |
| `tests/cli/test_cli.py` | modified | Added `test_app_run_install_uv_flag` verifying `--install-uv` CLI parsing. |

## Diff Highlights

- `src/awd_builder/scaffold/workflow.py`: `_run_guarded_agent` snapshots SHA-256 digests of files under `target` (ignoring `.git`, `__pycache__`, `node_modules`, `.venv`) before and after `run_agent(..., write=True)` and raises `WorkflowError` if any path outside `expected_rel` changed.
- `src/awd_builder/scaffold/app.py`: `ensure_tools(dry_run, *, install_uv=False)` raises `WorkflowError` with manual install instructions and `--install-uv` hint when `uv` is missing and `install_uv=False`, while keeping `dry_run=True` output unchanged.
- `src/awd_builder/scaffold/app.py`: `supported_integrations()` raises `WorkflowError("could not parse any supported integrations from 'specify integration list'")` when `supported` is empty.

## Tests Added or Updated

- `tests/scaffold/test_workflow_safety.py::ScaffoldSnapshotGuardTests::test_scaffold_succeeds_when_only_expected_component_file_is_written` — verifies normal component generation passes snapshot guard.
- `tests/scaffold/test_workflow_safety.py::ScaffoldSnapshotGuardTests::test_scaffold_fails_when_generator_creates_unexpected_file` — verifies unexpected file creation raises `WorkflowError`.
- `tests/scaffold/test_workflow_safety.py::ScaffoldSnapshotGuardTests::test_scaffold_fails_when_generator_modifies_existing_file` — verifies unexpected modification raises `WorkflowError`.
- `tests/scaffold/test_workflow_safety.py::ScaffoldSnapshotGuardTests::test_scaffold_fails_when_generator_deletes_existing_file` — verifies unexpected deletion raises `WorkflowError`.
- `tests/scaffold/test_workflow_safety.py::ScaffoldSnapshotGuardTests::test_scaffold_fails_when_script_generator_touches_unexpected_file` — verifies script implementation generation is also guarded.
- `tests/scaffold/test_app.py::AppScaffoldIdempotencyTests::test_ensure_tools_requires_install_uv_flag_when_uv_missing` — verifies `uv` is not auto-installed without `install_uv=True`.
- `tests/scaffold/test_app.py::AppScaffoldIdempotencyTests::test_ensure_tools_installs_uv_when_flag_enabled` — verifies `UV_INSTALL_COMMAND` runs when `install_uv=True`.
- `tests/scaffold/test_app.py::AppScaffoldIdempotencyTests::test_ensure_tools_dry_run_reports_uv_install_when_missing` — verifies `--dry-run` output is preserved.
- `tests/scaffold/test_app.py::AppScaffoldIdempotencyTests::test_supported_integrations_parses_unicode_and_ascii_tables_and_filters_none` — verifies `│` and `|` borders and `"none"` filtering.
- `tests/scaffold/test_app.py::AppScaffoldIdempotencyTests::test_supported_integrations_raises_when_zero_rows_parse` — verifies zero-row parse failure raises `WorkflowError`.
- `tests/cli/test_cli.py::CliDefaultTargetTests::test_app_run_install_uv_flag` — verifies `app run --install-uv` CLI option.

## Local Verification

- Commands run: `$env:PYTHONPATH = "src"; python -m unittest tests.scaffold.test_app tests.scaffold.test_workflow_safety tests.cli.test_cli tests.scaffold.test_scaffold_memory tests.scaffold.test_scripts_gates tests.scaffold.test_sop_generation -v` → `Ran 56 tests in 45.582s — OK`
- Note: `ruff` is not installed in the active shell environment; lint check was not run.

## Deviations from Assessment

None (C4 was deferred as resolved in `assessment.md`).

## Follow-ups

- Revisit C4 (concurrent component generation with isolated temp workspaces or batch-level snapshotting) if scaffold latency becomes a bottleneck.
- Mark C1–C3 as done in `docs/improvement-opportunities.md` after verification (`/speckit-bug-test`).
