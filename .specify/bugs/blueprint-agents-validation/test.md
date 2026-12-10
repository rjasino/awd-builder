# Bug Verification: Validate SOP blueprint before interactive review and specify component schemas in prompt

- **Slug**: blueprint-agents-validation
- **Tested**: 2026-12-05T12:57:30+08:00
- **Assessment**: ./assessment.md
- **Fix**: ./fix.md
- **Result**: verified

## Summary

The post-fix reproduction check and unit test suite confirm that `run_interview()` now rejects malformed `agents` entries before prompting for blueprint approval, and `build_sop_blueprint_prompt()` explicitly specifies the required top-level `agents`/`skills`/`commands`/`scripts`/`gates` schemas. No regressions were found across the 175-test suite.

## Checks Performed

| Check | Command / Action | Result | Notes |
|-------|------------------|--------|-------|
| Reproduction (post-fix) | `$env:PYTHONPATH="src"; python -m unittest tests/scaffold/test_sop_interview.py -v` (`test_run_interview_validates_plan_before_interactive_review`) | pass | `WorkflowError` raised before `review_blueprint()` prompts `input_fn` (mocked `run_agent`) |
| New / updated tests | `$env:PYTHONPATH="src"; python -m unittest tests/scaffold/test_sop_interview.py -v` | pass | 8/8 tests passed in 0.039s, including prompt schema assertions |
| Regression suite | `$env:PYTHONPATH="src"; python -m unittest discover -s tests` | pass | 175 tests ran in 3.213s (`OK (skipped=3)`) |
| Lint / type-check | `ruff check ...` | not-run | `ruff` not installed in environment |

## Output Excerpts

```text
test_run_interview_validates_plan_before_interactive_review (tests.scaffold.test_sop_interview.SopInterviewTests.test_run_interview_validates_plan_before_interactive_review) ... ok
test_sop_blueprint_prompt_forbids_inventing_policy (tests.scaffold.test_sop_interview.SopInterviewTests.test_sop_blueprint_prompt_forbids_inventing_policy) ... ok

----------------------------------------------------------------------
Ran 8 tests in 0.039s

OK
```

```text
----------------------------------------------------------------------
Ran 175 tests in 3.213s

OK (skipped=3)
```

## Residual Risks

- `test_sop_interview.py` mocks `run_agent`; live external LLM generator output was not invoked during automated testing (though the updated prompt now explicitly provides the required YAML schema for top-level components).

## Recommendation

Close the bug — verified via automated reproduction and full regression suite.
