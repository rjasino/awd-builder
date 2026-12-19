# Bug Verification: `enhance` fails with `[WinError 206] The filename or extension is too long` on Windows

- **Slug**: enhance-filename-too-long
- **Tested**: 2026-12-19
- **Assessment**: ./assessment.md
- **Fix**: ./fix.md
- **Result**: verified

## Summary

Verified that `run_agent("antigravity", ...)` no longer fails with `[WinError 206] The filename or extension is too long` on Windows when given prompts exceeding the 32,767-character command-line limit, and that all core, scaffold, and evals tests pass without regressions.

## Checks Performed

| Check | Command / Action | Result | Notes |
|-------|------------------|--------|-------|
| Reproduction (post-fix) | `$env:PYTHONPATH="src"; python -c "from pathlib import Path; from awd_builder.core.process import run_agent; p = 'Reply with only the word OK.\n\n' + ('# padding line\n' * 3000); ..."` | pass | Sent 45,030-character prompt to live `agy` via `run_agent('antigravity', ...)` in `plan` mode; returned `code=0, out='OK\n', err=''` |
| New / updated tests | `$env:PYTHONPATH="src"; python -m unittest tests/core/test_lib.py` | pass | 9/9 passed (`0.006s`), including `test_antigravity_long_prompt_is_sent_via_stdin_not_cli_args` |
| Regression suite (`core`) | `$env:PYTHONPATH="src"; python -m unittest discover -s tests/core` | pass | 13/13 passed (`0.046s`) |
| Regression suite (`scaffold`) | `$env:PYTHONPATH="src"; python -m unittest discover -s tests/scaffold` | pass | 102/102 passed (`8.955s`) |
| Regression suite (`evals`) | `$env:PYTHONPATH="src"; python -m unittest discover -s tests/evals` | pass | 38 ran, 1 skipped (`0.974s`) |

## Output Excerpts

```text
len= 45030
code= 0 out= 'OK\n' err= ''
```

```text
Ran 13 tests in 0.046s — OK
Ran 102 tests in 8.955s — OK
Ran 38 tests in 0.974s — OK (skipped=1)
```

## Residual Risks

- The full `awd-builder enhance` interactive flow in `D:\Document\Projects\game-ako-content` was not run directly (outside this workspace), though its failing `run_agent("antigravity", ...)` subprocess call was verified live with a 45,030-character prompt.

## Recommendation

Close the bug — verified end-to-end against both unit/regression suites and a live 45,030-character `agy` invocation on Windows.
