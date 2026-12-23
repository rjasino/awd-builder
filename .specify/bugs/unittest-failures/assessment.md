# Bug Assessment: unittest discover failures (symlinks, private import, module size)

- **Slug**: unittest-failures
- **Created**: 2026-12-22
- **Source**: pasted text (plan.md from this session, based on `python -m unittest discover -s tests -t .`)
- **Verdict**: valid
- **Severity**: low

## Report (summarized)
242 tests ran with 2 failures and 8 errors (all subtests). The failures were in `tests/test_structure.py`, and the errors were `WinError 1314` in `tests/scaffold/test_script_runtime.py`.

## Symptom
The suite fails on Windows and violates the repo's structural rules. Expected: all tests pass, or are skipped when the environment can't support them.

## Reproduction
1. Run `python -m unittest discover -s tests -t .` on unprivileged Windows.

## Suspected Code Paths
- `tests/scaffold/test_script_runtime.py` (`test_retrofit_rejects_escaping_entrypoints`, `test_retrofit_preserves_existing_destination`) — `Path.symlink_to` needs a privilege the process lacks.
- `src/awd_builder/plan/loader.py` — imports the private `_check_safe_relative_file` from `validation`.
- `src/awd_builder/scaffold/enhance.py` (406 code lines) and `scaffold/interview.py` (401) — over the 400-line limit.

## Root Cause Hypothesis
Confidence: high. The symlink errors come from the environment. The other two are code-structure violations.

## Proposed Remediation
**Preferred**:
- Skip the symlink subtests when symlinks are unavailable.
- Make the function public as `check_safe_relative_file`.
- Move helpers into `scaffold/enhance_helpers.py` and `scaffold/interview_prompt.py`.

**Files likely to change**:
- `tests/scaffold/test_script_runtime.py`
- `src/awd_builder/plan/{validation,loader}.py`
- `src/awd_builder/scaffold/{enhance,interview}.py`
- the two new modules

**Tests to add or update**: none beyond the existing structure tests.

## Risks & Considerations
- `interview.py` re-exports the moved names, so existing imports keep working.
- Symlink coverage is skipped locally on Windows without privilege, and still runs elsewhere.

## Open Questions
- None.
