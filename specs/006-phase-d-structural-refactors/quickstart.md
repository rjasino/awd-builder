# Quickstart: Validating Phase D

Prerequisites: a virtualenv with the package installed in editable mode and dev dependencies.

## Baseline (2026-12-20, commit `1d4c014`)
- `python -m unittest discover -s tests`: 257 tests run (3 skipped). Pre-existing issues on Windows: 8 symlink-privilege errors, 1 stale help snapshot (`awd-builder_app_run.txt` from `--install-uv`), 2 structure test failures (`plan/loader.py` private import `_check_safe_relative_file`; `scaffold/enhance.py` 406 lines and `scaffold/interview.py` 401 lines).
- `ruff`: not installed in `.venv` (check `ruff` if installed in CI/dev env).

1. Baseline (before a step): `python -m unittest discover -s tests` and `ruff check` both pass.
2. Parity: `awd-builder sync --target <fixture>` before and after the step, then diff the output trees. They must be identical.
3. D5: cause a `WorkflowError` in each command (e.g. a missing plan). The message and exit code are the same across commands, and only `cli/main.py` catches `WorkflowError`.
4. D3/D4: rename a workflow plan to `custom.yaml` and run `sync --plan custom.yaml`. The result is unchanged. A plan with only `model` works. A plan with conflicting `model` and `generator_model` fails with a clear error.
5. D2: for each migrated harness, the golden output tests pass and its metadata is defined only in `core/harnesses.py`.
6. D6: run the evals runner tests. No `redirect_stdout` remains in `src/`.
7. Finish: run the full suite and `ruff check`, update `docs/architecture.md` and tick the D items in `docs/improvement-opportunities.md`.
