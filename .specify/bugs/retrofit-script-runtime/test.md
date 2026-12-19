# Bug Verification: Add `awd-builder scaffold runtime` to retrofit script runtime without touching agents, skills, or commands

- **Slug**: retrofit-script-runtime
- **Tested**: 2026-12-19T11:13:45+08:00
- **Assessment**: ./assessment.md
- **Fix**: ./fix.md
- **Result**: verified

## Summary

Verified that `awd-builder scaffold runtime` (and `retrofit_script_runtime()`) migrates starter-stub scripts and synced gate commands on an already-scaffolded workflow to the new runtime while leaving existing canonical agents, skills, and commands byte-for-byte untouched, and warns while keeping custom scripts as is. All new and regression tests in `tests/scaffold`, `tests/core`, `tests/plan`, and `tests/sync` pass.

## Checks Performed

| Check | Command / Action | Result | Notes |
|-------|------------------|--------|-------|
| Reproduction (post-fix) | Scaffolded a `shell` workflow in a temp directory, synced to `claude-code`, then ran `main(["scaffold", "runtime", str(root), "--runtime", "python"])` | pass | `REPRO_PASS rc= 0`; `run.sh` replaced by `run.py`, canonical `worker.md` unchanged byte-for-byte, `.claude/agents/worker.md` updated to `python .../run.py` |
| New / updated tests | `$env:PYTHONPATH="src"; python -m unittest tests/scaffold/test_script_runtime.py` | pass | 14/14 passed (`0.355s`), including all 4 `RetrofitRuntimeTests` cases |
| Regression suite (`scaffold`) | `$env:PYTHONPATH="src"; python -m unittest discover -s tests/scaffold -q` | pass | 106/106 passed (`24.944s`) |
| Regression suite (`core`, `plan`, `sync`) | `$env:PYTHONPATH="src"; python -m unittest discover -s tests/core -q; python -m unittest discover -s tests/plan -q; python -m unittest discover -s tests/sync -q` | pass | `core`: 13/13 (`0.065s`); `plan`: 27/27 (`0.014s`); `sync`: 33 ran, 2 skipped (`1.365s`) |
| Lint / type-check | — | not-run | No standalone linter or type-checker configured |

## Output Excerpts

```text
  [script] migrated check: shell (run.sh) -> python (run.py)
  synced 1 file(s) for: claude-code
REPRO_PASS rc= 0
```

```text
Ran 14 tests in 0.355s — OK
Ran 106 tests in 24.944s — OK
Ran 13 tests in 0.065s — OK
Ran 27 tests in 0.014s — OK
Ran 33 tests in 1.365s — OK (skipped=2)
```

## Residual Risks

- If an already-generated canonical agent, skill, or command mentions the old entrypoint filename (e.g., `run.sh`) in its own markdown prose outside the synced gate block, `retrofit_script_runtime()` intentionally preserves that file and emits a warning so the user can update the prose if needed.
- Custom scripts with non-starter implementation logic are kept as is with a warning and must be translated manually if the user wants to move them off the unavailable runtime.

## Recommendation

Close the bug — verified end-to-end against both the post-fix reproduction scenario and the unit/regression test suites.
