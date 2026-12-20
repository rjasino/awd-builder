# Bug Fix: Remaining Improvement Backlog Items (E1, E2 + gitignore slash bug)

- **Slug**: remaining-polish-items
- **Fixed**: 2026-12-20
- **Assessment**: ./assessment.md
- **Status**: applied

## Summary

Completed **E1** (added missing unit tests for `validate_plan` folder/duplicate-name edge cases, `ensure_gitignore_rules`, `supported_integrations` edge cases, and `scripts/install.py`), **E2** (added `[tool.ruff.lint]`, `[tool.pytest.ini_options]`, and `[tool.mypy]` configuration to `pyproject.toml`), and updated [docs/improvement-opportunities.md](file:///D:/Document/Projects/awd-builder/docs/improvement-opportunities.md) checkboxes and notes. While adding the **E1** `ensure_gitignore_rules` test, a real slash-normalization bug was discovered in `src/awd_builder/core/fs.py` and fixed minimally. **C4** (optional concurrency) and **D7** (deferred module split) remain unchecked as scoped.

## Changes

| File | Change | Notes |
|------|--------|-------|
| `tests/plan/test_validation_edges.py` | added | Tests for `validate_plan` relative/absolute/`..`/shape-invalid `folders` and cross-kind duplicate component names. |
| `tests/test_install_script.py` | added | Mocked unit tests for `scripts/install.py` (`source_version`, `installed_version`, `main` no-op/install/upgrade). |
| `tests/core/test_lib.py` | modified | Added `EnsureGitignoreRulesTests` (missing file, CRLF & slash variants, missing trailing newline, idempotency). |
| `tests/scaffold/test_app.py` | modified | Added `supported_integrations` edge-case tests (blank/separator-only rows, `none`-only table). |
| `src/awd_builder/core/fs.py` | modified | Normalized both existing `.gitignore` lines and incoming rules with `.strip("/")` so `/build` deduplicates against `build/`. |
| `pyproject.toml` | modified | Added `[tool.ruff.lint]` (`select = ["E", "F", "I", "B", "UP"]`), `[tool.pytest.ini_options]`, and `[tool.mypy]`. |
| `docs/improvement-opportunities.md` | modified | Checked off **E1** and **E2**; updated **D7** line counts (`403`, `391`, `407`) and noted **C4** snapshot-isolation prerequisite. |

## Diff Highlights

In `src/awd_builder/core/fs.py`:

```python
existing_rules = {line.strip().strip("/") for line in existing.splitlines() if line.strip()}
additions = []
for comment, rule in rules_with_comments:
    normalized = rule.strip("/")
    if normalized in existing_rules:
        continue
    additions.append(f"{comment}\n{rule}\n")
    existing_rules.add(normalized)
```

In `pyproject.toml`:

```toml
[tool.ruff.lint]
select = ["E", "F", "I", "B", "UP"]

[tool.pytest.ini_options]
testpaths = ["tests"]

[tool.mypy]
python_version = "3.9"
ignore_missing_imports = true
check_untyped_defs = false
```

## Tests Added or Updated

- `tests/plan/test_validation_edges.py::ValidationEdgeTests.test_validate_plan_accepts_relative_folders` — accepts valid relative folder paths.
- `tests/plan/test_validation_edges.py::ValidationEdgeTests.test_validate_plan_rejects_absolute_folder_path` — rejects absolute folder paths.
- `tests/plan/test_validation_edges.py::ValidationEdgeTests.test_validate_plan_rejects_parent_traversal_in_folders` — rejects `../outside`, `a/../b`, and `..`.
- `tests/plan/test_validation_edges.py::ValidationEdgeTests.test_validate_plan_rejects_invalid_folders_shape` — rejects non-list, empty string, and non-string entries.
- `tests/plan/test_validation_edges.py::ValidationEdgeTests.test_validate_plan_rejects_duplicate_names_across_kinds` — rejects duplicate names across `agents`/`skills`, `agents`/`commands`, and `skills`/`commands`.
- `tests/test_install_script.py::InstallScriptTests.*` (6 tests) — covers `source_version` (present/missing), `installed_version` (found/absent), and `main` (no-op/install/upgrade).
- `tests/core/test_lib.py::EnsureGitignoreRulesTests.*` (3 tests) — covers creating `.gitignore`, CRLF + leading/trailing slash deduplication, missing trailing newline, and idempotency.
- `tests/scaffold/test_app.py::AppScaffoldIdempotencyTests.test_supported_integrations_ignores_blank_and_separator_only_rows` — ignores blank and box-drawing separator rows.
- `tests/scaffold/test_app.py::AppScaffoldIdempotencyTests.test_supported_integrations_raises_when_only_none_row_present` — raises when only `none` row is present.

## Local Verification

- `python -c "import tomllib, pathlib; tomllib.loads(pathlib.Path('pyproject.toml').read_text(encoding='utf-8')); print('pyproject.toml OK')"` → `pyproject.toml OK`
- `python -m unittest tests.plan.test_validation_edges tests.test_install_script tests.core.test_lib tests.scaffold.test_app -v` → `Ran 41 tests in 0.064s — OK`
- `python -m unittest discover -s tests` (run without `PYTHONPATH=src`) → surfaced pre-existing environment/repo issues unrelated to this fix:
  - 21 modules failed to import when `PYTHONPATH=src` wasn't set (their `sys.path.insert` points to `tests/src` instead of `src`).
  - 8 subtests in `tests/scaffold/test_script_runtime.py` failed with Windows `OSError: [WinError 1314]` (symlink privilege not held).
  - 1 failure in `tests/test_structure.py::test_no_module_exceeds_max_code_lines`: `[('scaffold/enhance.py', 407), ('scaffold/interview.py', 401)]` (pre-existing **D7** module-size threshold breach).
- `ruff` / `mypy` / `pytest` → not installed in the active Python 3.14.2 environment (`ruff` not on `PATH` and `No module named ruff`).

## Deviations from Assessment

- **Scope expansion to `src/awd_builder/core/fs.py`**: The new `EnsureGitignoreRulesTests.test_handles_crlf_and_slash_deduplication_variants` test caught a real bug where existing `.gitignore` entries with a leading slash (e.g., `/build`) were not deduplicated against incoming rules without a leading slash (e.g., `build/`). Fixed by normalizing both `existing_rules` and incoming `rule` with `.strip("/")`.

## Follow-ups

- Run `ruff check src tests scripts` once `ruff` is installed in the dev environment to verify any newly enabled `I`, `B`, or `UP` findings.
- Note that `tests/test_structure.py::test_no_module_exceeds_max_code_lines` currently fails on `scaffold/enhance.py` (407 lines) and `scaffold/interview.py` (401 lines) — worth revisiting **D7** or adjusting the threshold in a dedicated follow-up.
- **C4** (concurrent scaffolding) remains optional; if implemented later, isolate `_snapshot_tree` per worker or validate combined expected paths after the batch.
