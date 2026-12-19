# Bug Fix: Add `awd-builder scaffold runtime` to retrofit script runtime without touching agents, skills, or commands

- **Slug**: retrofit-script-runtime
- **Fixed**: 2026-12-19T11:12:15+08:00
- **Assessment**: ./assessment.md
- **Status**: applied

## Summary

Added `retrofit_script_runtime()` in `src/awd_builder/scaffold/scripts.py` and exposed it via `awd-builder scaffold runtime` in `src/awd_builder/cli/commands/scaffold.py`. Users can now switch `script_runtime` (or a single script's `runtime`) on an already-scaffolded workflow and re-sync harness gate commands without modifying or regenerating existing canonical agents, skills, or commands.

## Changes

| File | Change | Notes |
|------|--------|-------|
| `src/awd_builder/scaffold/scripts.py` | modified | Added `retrofit_script_runtime()`, `_is_starter_stub()`, and `_warn_stale_component_refs()` |
| `src/awd_builder/cli/commands/scaffold.py` | modified | Added `run_runtime_cmd()` and registered `awd-builder scaffold runtime` subcommand |
| `tests/scaffold/test_script_runtime.py` | modified | Added 4 tests in `RetrofitRuntimeTests` covering starter migration, custom script preservation, stale prose warnings, and CLI `--dry-run`/apply |

## Diff Highlights (optional)

```python
        old_entry_path = script_dir / old_entry
        new_entry_path = script_dir / new_entry
        if old_entry_path.is_file() and not _is_starter_stub(old_entry_path, script, old_runtime):
            output_fn(
                f"  [warning] script '{name}' has custom implementation in "
                f"{(CANONICAL_SCRIPTS / name / old_entry).as_posix()}; keeping custom script as is"
            )
            summary["kept_custom"].append(name)
            continue
```

## Tests Added or Updated

- `tests/scaffold/test_script_runtime.py::RetrofitRuntimeTests.test_retrofit_starter_preserves_agents_skills_commands` — verifies `shell` -> `python` migration updates `workflow-plan.yaml`, `spec.yaml`, entrypoint (`run.py` created, `run.sh` removed), canonical manifest, and synced gate commands while leaving canonical agents/skills/commands byte-for-byte untouched.
- `tests/scaffold/test_script_runtime.py::RetrofitRuntimeTests.test_retrofit_warns_and_keeps_custom_script_but_migrates_starter` — verifies customized scripts emit a warning and are kept as is (including their `spec.yaml`) while unmodified starter scripts in the same workflow are migrated.
- `tests/scaffold/test_script_runtime.py::RetrofitRuntimeTests.test_retrofit_warns_on_stale_component_prose_without_modifying_file` — verifies a warning is emitted if a canonical agent/skill/command mentions the old entrypoint filename in prose, without modifying the file.
- `tests/scaffold/test_script_runtime.py::RetrofitRuntimeTests.test_cli_scaffold_runtime_dry_run_and_apply` — verifies `awd-builder scaffold runtime <path> --runtime node --dry-run` and `--runtime node` end-to-end.

## Local Verification

- Commands run:
  - `$env:PYTHONPATH="src"; python -m unittest tests/scaffold/test_script_runtime.py` → `Ran 14 tests in 0.355s` (`OK`)
  - `$env:PYTHONPATH="src"; python -m unittest discover -s tests/scaffold -q` → `Ran 106 tests in 24.944s` (`OK`)
- Manual checks: none

## Deviations from Assessment

- Did not modify `src/awd_builder/scaffold/reconcile.py`: `enhance`'s plan reconciliation already handles LLM-driven plan diffs, whereas the new `retrofit_script_runtime()` in `scripts.py` + `awd-builder scaffold runtime` provides the deterministic, script-only retrofit path without touching `reconcile.py`.

## Follow-ups

- Run `/speckit-bug-test slug=retrofit-script-runtime` to record the verification report.
- Document `awd-builder scaffold runtime` in `README.md` if desired.
