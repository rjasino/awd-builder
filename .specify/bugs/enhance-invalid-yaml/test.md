# Bug Verification: Extract YAML from prose-wrapped enhancement output and suppress plan-confirmation prompts

- **Slug**: enhance-invalid-yaml
- **Tested**: 2026-12-18T16:00:20+08:00
- **Assessment**: ./assessment.md
- **Fix**: ./fix.md
- **Result**: partial

## Summary

All new unit tests and the `tests/scaffold` and `tests/core` regression suites pass after the fix, confirming that `extract_yaml_text` and `enhance_workflow` handle prose-wrapped YAML output (including `Please review the plan and confirm:`) without regressions. The overall result is marked `partial` because live end-to-end reproduction against the external project `D:\Document\Projects\second-seat-real` with a live AI generator CLI was not executed.

## Checks Performed

| Check | Command / Action | Result | Notes |
|-------|------------------|--------|-------|
| Reproduction (post-fix) | Run `awd-builder enhance --instructions docs/enhancement.md --scope auto` in `D:\Document\Projects\second-seat-real` | skipped | External workspace + live network/LLM CLI call; simulated via mocked `run_agent` in `test_process_enhance_extracts_yaml_wrapped_in_plan_prose` |
| New / updated tests | `$env:PYTHONPATH="src"; python -m unittest tests/scaffold/test_interview.py tests/scaffold/test_enhance_unified.py tests/core/test_lib.py -q` | pass | 36 tests in 0.347s (`OK`), including `test_extract_yaml_text_strips_surrounding_prose` and `test_process_enhance_extracts_yaml_wrapped_in_plan_prose` |
| Regression suite (`scaffold`) | `$env:PYTHONPATH="src"; python -m unittest discover -s tests/scaffold -q` | pass | 92 tests in 11.342s (`OK`) |
| Regression suite (`core`) | `$env:PYTHONPATH="src"; python -m unittest discover -s tests/core -q` | pass | 12 tests in 0.047s (`OK`) |
| Lint / type-check | — | not-run | No standalone linter/type-checker configured or invoked |

## Output Excerpts

```text
----------------------------------------------------------------------
Ran 92 tests in 11.342s

OK
```

```text
----------------------------------------------------------------------
Ran 12 tests in 0.047s

OK
```

## Residual Risks

- If a live generator CLI running in `plan` mode still responds with only `"Please review the plan and confirm:"` and omits the YAML block entirely despite the updated prompt instructions, `yaml.safe_load` will still raise `WorkflowError` because no YAML payload is present to extract.

## Recommendation

Hold — automated unit and regression tests pass, but live end-to-end verification in `D:\Document\Projects\second-seat-real` (`awd-builder enhance --instructions docs/enhancement.md --scope auto`) is needed to confirm the live generator CLI now returns extractable YAML.
