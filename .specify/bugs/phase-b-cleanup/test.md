# Bug Verification: Phase B Wording and Dead Code Cleanup

- **Slug**: phase-b-cleanup
- **Tested**: 2026-12-19T17:52:10+08:00
- **Assessment**: ./assessment.md
- **Fix**: ./fix.md
- **Result**: verified

## Summary

All Phase B dead symbols, redundant aliases, unused parameters, and top-level shims are removed with zero remaining references in `src/` or `tests/`, and all 120 tests across the 10 Phase B-affected test modules pass with no regressions.

## Checks Performed

| Check | Command / Action | Result | Notes |
|-------|------------------|--------|-------|
| Reproduction (post-fix) | `git grep -n -E "EXTERNAL_SKILLS\|AGENT_FORMAT_HINTS\|is_eval_route_excluded\|run_codex_eval\|_markdown_parts\|_load_manifest\|_component_name\|awd_builder\.(lib\|app\|overrides\|switch\|enhance)\b" src tests` and `Test-Path` on the 5 shims | pass | Zero remaining references to removed symbols/shims (only `DEFAULT_EXTERNAL_SKILLS` and `test_reserved_memory_component_names_fail_before_creating_project_files`); all 5 shim files return `False` |
| Targeted & new tests | `.venv\Scripts\python.exe -m unittest tests/core/test_lib.py tests/evals/test_evals.py tests/plan/test_harness_plans.py tests/scaffold/test_app.py tests/scaffold/test_scaffold_memory.py tests/scaffold/test_scripts_gates.py tests/sync/test_enhance.py tests/sync/test_golden_outputs.py tests/sync/test_sync.py tests/test_package_data.py` | pass | `Ran 120 tests in 9.567s` — `OK (skipped=2)` |
| Full regression suite | `.venv\Scripts\python.exe -m unittest discover -s tests` (run on final code in fix step) | pass (vs. baseline) | `Ran 246 tests in 15.385s`, `FAILED (failures=2, errors=8, skipped=3)` — identical pre-existing `test_structure.py` (2 failures) and Windows symlink privilege `test_script_runtime.py` (8 errors) as baseline (`244 tests`, `failures=2, errors=8, skipped=3`), plus 2 new passing tests |
| Lint | `ruff check` / `.venv\Scripts\python.exe -m ruff check` | not-run | `ruff` is not installed in `.venv` or on `PATH` |

## Output Excerpts

```text
Ran 120 tests in 9.567s

OK (skipped=2)
```

## Residual Risks

- `ruff check` could not be executed locally because `ruff` is not installed in `.venv`; run `ruff check` in CI or an environment with dev dependencies installed.
- External scripts (outside this repository) that previously imported `awd_builder.lib`, `awd_builder.app`, `awd_builder.overrides`, `awd_builder.switch`, or `awd_builder.enhance` will need to import from the respective subpackages (`core`, `plan`, `scaffold`, `sync`, `evals`).

## Recommendation

Close the bug — verified across all Phase B targets and test suites; run `ruff check` in CI/dev environment with `ruff` installed before merging.
