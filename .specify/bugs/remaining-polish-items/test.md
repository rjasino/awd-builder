# Bug Verification: Remaining Improvement Backlog Items (E1, E2 + gitignore slash bug)

- **Slug**: remaining-polish-items
- **Tested**: 2026-12-20
- **Assessment**: ./assessment.md
- **Fix**: ./fix.md
- **Result**: partial

## Summary

All **E1** unit tests and the `ensure_gitignore_rules` slash-normalization fix pass (`41/41` targeted tests, `285/298` passing in the full suite with zero regressions from this fix), and `pyproject.toml` parses cleanly with all **E2** tool sections present. Overall result is marked `partial` because `ruff`, `mypy`, and `pytest` are not installed in this environment, so the newly enabled `[tool.ruff.lint]` rules (`E,F,I,B,UP`) could not be executed.

## Checks Performed

| Check | Command / Action | Result | Notes |
|-------|------------------|--------|-------|
| Reproduction (post-fix: `pyproject.toml` config) | `python -c "import tomllib, pathlib; ..."` | pass | Verified `[tool.ruff.lint].select`, `[tool.pytest.ini_options].testpaths`, `[tool.mypy].python_version`. |
| New / updated tests | `$env:PYTHONPATH="src"; python -m unittest tests.plan.test_validation_edges tests.test_install_script tests.core.test_lib tests.scaffold.test_app -v` | pass | `Ran 41 tests in 0.057s — OK`. Includes `ensure_gitignore_rules` `/build` vs `build/` regression test. |
| Regression suite | `$env:PYTHONPATH="src"; python -m unittest discover -s tests` | fail (pre-existing only) | `Ran 298 tests in 52.150s`: 285 passed, 3 skipped, 2 pre-existing failures + 8 Windows symlink privilege errors (none from this fix). |
| Lint / type-check | `ruff check`, `mypy`, `pytest` | not-run | Tools are not installed in the active Python 3.14.2 environment. |

## Output Excerpts

Targeted test suite:

```text
Ran 41 tests in 0.057s

OK
```

`pyproject.toml` config check:

```text
pyproject.toml config verified
```

Full regression suite (only pre-existing / environment-specific failures):

```text
FAIL: test_help_matches_baseline (cli.test_help_snapshot.HelpSnapshotTests.test_help_matches_baseline) (name='awd-builder_app_run.txt')
AssertionError: 'usag[50 chars]un] [--install-uv]...' != 'usag[50 chars]un] [path]...'

FAIL: test_no_module_exceeds_max_code_lines (test_structure.StructureTests.test_no_module_exceeds_max_code_lines)
AssertionError: Lists differ: [('scaffold/enhance.py', 407), ('scaffold/interview.py', 401)] != []

ERROR: test_retrofit_preserves_existing_destination / test_retrofit_rejects_escaping_entrypoints (8 subtests)
OSError: [WinError 1314] A required privilege is not held by the client
```

```text
Ran 298 tests in 52.150s

FAILED (failures=2, errors=8, skipped=3)
```

## Residual Risks

- Newly added `[tool.ruff.lint]` rules (`E, F, I, B, UP`) have not yet been executed against `src/`, `tests/`, or `scripts/` because `ruff` is not installed locally; running `ruff check src tests scripts` in an environment with `ruff` may surface existing lint findings.
- Pre-existing test failures remain unrelated to this bug:
  - `tests/cli/test_help_snapshot.py` (`awd-builder_app_run.txt` snapshot predates `--install-uv` from Phase C2).
  - `tests/test_structure.py` (`scaffold/enhance.py` at 407 lines and `scaffold/interview.py` at 401 lines exceed the module max-lines check — tied to deferred **D7**).
  - `tests/scaffold/test_script_runtime.py` (8 symlink subtests require Windows Developer Mode / elevated symlink privileges).
- **C4** (concurrent scaffolding) and **D7** (splitting large scaffold modules) remain intentionally unchecked in `docs/improvement-opportunities.md`.

## Recommendation

Hold final sign-off on **E2** until `ruff check src tests scripts` is run in an environment with `ruff>=0.4` installed; otherwise **E1** and the `ensure_gitignore_rules` slash-normalization fix are verified and ready. Optionally open separate follow-ups to refresh the `awd-builder_app_run.txt` help snapshot and address the two modules flagged by `test_structure.py` (`scaffold/enhance.py` and `scaffold/interview.py`).
