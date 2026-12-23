# Bug Fix: unittest discover failures

- **Slug**: unittest-failures
- **Fixed**: 2026-12-22
- **Assessment**: ./assessment.md
- **Status**: applied

## Summary
Skipped the symlink subtests when the process can't create symlinks, made the cross-module import public, split the two oversized modules, and disabled ANSI colors in the CLI help snapshot test so it passes in interactive Python 3.14 TTYs.

## Changes

| File | Change | Notes |
|------|--------|-------|
| `tests/scaffold/test_script_runtime.py` | modified | `_symlinks_supported()` probe and `skipTest` on symlink subtests |
| `tests/cli/test_help_snapshot.py` | modified | added `NO_COLOR=1` and `PYTHON_COLORS=0` to `patch.dict(os.environ, ...)` |
| `src/awd_builder/plan/validation.py` | modified | `_check_safe_relative_file` renamed to `check_safe_relative_file` |
| `src/awd_builder/plan/loader.py` | modified | updated import and call |
| `src/awd_builder/scaffold/enhance.py` | modified | moved 3 helpers out (now under the 400-line limit) |
| `src/awd_builder/scaffold/enhance_helpers.py` | added | `resolve_request_text`, `list_canonical_paths`, `plan_summary` |
| `src/awd_builder/scaffold/interview.py` | modified | moved prompt builder and YAML extractor out and re-exported them |
| `src/awd_builder/scaffold/interview_prompt.py` | added | `build_interview_prompt`, `extract_yaml_text` |

## Tests Added or Updated
- Existing `tests/test_structure.py` checks pin the size and private-import rules.
- The symlink subtests in `test_script_runtime.py` now skip instead of erroring.
- `tests/cli/test_help_snapshot.py::HelpSnapshotTests.test_help_matches_baseline` now disables ANSI colors (`NO_COLOR=1`, `PYTHON_COLORS=0`) so all 22 help snapshots match plain-text baselines in interactive TTYs.

## Local Verification
- `python -m unittest discover -s tests -t .` → 242 tests, OK (skipped=11)
- `FORCE_COLOR=1 PYTHON_COLORS=1 python -m unittest tests.cli.test_help_snapshot -v` → OK (1 test, 0.041s)
- `FORCE_COLOR=1 PYTHON_COLORS=1 python -m unittest discover -s tests -t .` → exit code 0, 242 tests, 0 failures, 0 errors

## Deviations from Assessment
- **Scope expansion (newly discovered in interactive TTY):** The assessment was run in a non-TTY piped shell, which hid 22 failures in `tests/cli/test_help_snapshot.py`. On Python 3.14, `argparse` emits ANSI color escape codes automatically when stdout is a TTY (reproducible with `PYTHON_COLORS=1` and `FORCE_COLOR=1`). Added `NO_COLOR=1` and `PYTHON_COLORS=0` alongside `COLUMNS=80` in `test_help_snapshot.py` to keep snapshot comparisons deterministic. `assessment.md` was left untouched.

## Follow-ups
- Enable Windows Developer Mode to run the symlink tests locally.
- Source files were rewritten with LF line endings. Git warns it will normalise them to CRLF, and the diff is small.
