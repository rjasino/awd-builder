# Contract: Public Interface (must not change)

## Command line

- Executable: `awd-builder` (console script → `awd_builder.cli:main`) and `python -m awd_builder`.
- Subcommands (unchanged): `init`, `sync`, `switch`, `enhance`, `evals` (incl. `init`, `run`, `diagnose`), `overrides` (init), `app` (init/run).
- `main(argv=None) -> int`: `0` success, non-zero failure; expected failures are `WorkflowError`, printed to stderr, no traceback.
- Normal output on stdout, diagnostics on stderr.
- Commands that write files stay idempotent.

Verification: golden-output test + `tests/cli/test_cli.py` assert parser structure, exit codes, and stdout/stderr split. Snapshot of `awd-builder --help` and each subcommand `--help` is captured before the refactor and diffed after.

## Python import compatibility (one release)

| Old import | Behavior |
|---|---|
| `awd_builder.cli.main`, `build_parser` | Available (re-exported from `cli/__init__.py`) |
| `awd_builder.lib.*`, `.sync.*`, `.evals.*`, `.scaffold.*`, `.app.*`, `.overrides.*`, `.switch.*`, `.enhance.*` public names | Available via shim modules re-exporting new locations |
| Underscore-prefixed names | Not guaranteed; promoted to public names in the new location where shared |

## Packaging

- Wheel/sdist include `resources/templates/*.yaml`, `resources/skills/**/*.md`, `resources/commands/*.md`.
- `awd_builder.__version__` remains the single version source read by `scripts/install.py`.
