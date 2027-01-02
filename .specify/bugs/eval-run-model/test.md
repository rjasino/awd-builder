# Bug Verification: Allow setting the model for `evals run`

- **Slug**: eval-run-model
- **Tested**: 2027-01-02
- **Assessment**: ./assessment.md
- **Fix**: ./fix.md
- **Result**: verified

## Summary

`awd-builder evals run` now exposes `--model MODEL`, rejects combining it with multiple harnesses, forwards it to `run_agent()` for both routing and outcome/gate evaluations, and records it in routing results/summaries and outcome JSON reports. All unit tests in `tests/evals` and `tests/cli/test_help_snapshot` pass with no regressions.

## Checks Performed

| Check | Command / Action | Result | Notes |
|-------|------------------|--------|-------|
| Reproduction (post-fix) | `python -m awd_builder evals run --help` | pass | Displays `--model MODEL` with single-harness help text |
| New / updated tests + eval suite | `python -m unittest discover -s tests/evals` | pass | 55 tests passed (1 skipped), including `--model` forwarding, recording, and multi-harness rejection |
| CLI help snapshot regression | `python -m unittest tests.cli.test_help_snapshot` | pass | 2 tests passed |
| Live harness CLI invocation | n/a | skipped | Avoids external CLI/API calls and token spend; `run_agent()` already had `--model` handling |

## Output Excerpts

```text
                             --all-harnesses) [--model MODEL]
  --model MODEL         model override passed to the evaluated harness CLI
```

```text
Ran 55 tests in 2.747s

OK (skipped=1)
```

```text
Ran 2 tests in 0.072s

OK
```

## Residual Risks

- **No live harness CLI run**: Subprocess calls to `claude`, `codex`, `opencode`, and `antigravity` were mocked; passing a model name unsupported by a specific CLI will still fail at runtime inside that CLI.
- **Documentation**: `README.md` has not yet been updated to mention `--model` for `evals run`.

## Recommendation

Close the bug — verified across CLI help output, unit tests for routing and outcome suites, multi-harness rejection, and snapshot tests.
