# Bug Verification: unittest discover failures

- **Slug**: unittest-failures
- **Tested**: 2026-12-22
- **Assessment**: ./assessment.md
- **Fix**: ./fix.md
- **Result**: partial

## Summary
The original failures and the 22 newly discovered interactive-TTY help snapshot failures no longer reproduce, and the full suite is green even with colors forced. The 8 symlink subtests are skipped on this machine, so their behaviour was not exercised here.

## Checks Performed

| Check | Command / Action | Result | Notes |
|-------|------------------|--------|-------|
| Reproduction (post-fix) | `python -m unittest discover -s tests -t .` | pass | 0 failures, 0 errors |
| New / updated tests | `python -m unittest tests.test_structure tests.scaffold.test_script_runtime tests.scaffold.test_interview` | pass | 31 tests, 8 skipped (symlinks) |
| Regression suite | full discover | pass | 242 tests, OK (skipped=11) |
| Help snapshots (colors forced) | `FORCE_COLOR=1 PYTHON_COLORS=1 python -m unittest tests.cli.test_help_snapshot -v` | pass | 1 test (22 subtests), 0.041s |
| Full suite (colors forced) | `FORCE_COLOR=1 PYTHON_COLORS=1 python -m unittest discover -s tests -t .` | pass | exit code 0, 242 tests, 0 failures, 0 errors |
| Lint / type-check | n/a | not-run | none configured or run |

## Output Excerpts
```
Ran 242 tests in 13.7s
OK (skipped=11)

# With FORCE_COLOR=1 PYTHON_COLORS=1:
test_help_matches_baseline (tests.cli.test_help_snapshot.HelpSnapshotTests.test_help_matches_baseline) ... ok
Ran 242 tests in 13.692s (exit code 0)
```

## Residual Risks
- Symlink retrofit tests are not exercised on this unprivileged Windows host. Run them on Linux CI or with Developer Mode enabled.
- The assessment's reproduction was run, but the symlink path remains unverified here, so the result is `partial`.

## Recommendation
Close once the symlink tests have passed in an environment that supports symlinks.
