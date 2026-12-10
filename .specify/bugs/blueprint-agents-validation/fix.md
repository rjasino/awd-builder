# Bug Fix: Validate SOP blueprint before interactive review and specify component schemas in prompt

- **Slug**: blueprint-agents-validation
- **Fixed**: 2026-12-05T12:56:00+08:00
- **Assessment**: ./assessment.md
- **Status**: applied

## Summary

Updated `build_sop_blueprint_prompt()` to explicitly specify the required top-level `agents`, `skills`, `commands`, `scripts`, and `gates` YAML structures (including `name` and `description` mappings), and updated `run_interview()` to validate the generated plan before running `review_blueprint()` so invalid plans fail fast before prompting the user for approval.

## Changes

| File | Change | Notes |
|------|--------|-------|
| `src/awd_builder/scaffold/prompts.py` | modified | Added explicit top-level `agents`/`skills`/`commands`/`scripts`/`gates` schema examples and `name`/`description` rule to `build_sop_blueprint_prompt()` |
| `src/awd_builder/scaffold/interview.py` | modified | Moved initial `validate_plan(plan)` before `review_blueprint()`, reset `blueprint_approved` to `False` when `open_questions` are present under review/approve, and re-validated after `review_blueprint()` |
| `tests/scaffold/test_sop_interview.py` | modified | Added assertions for top-level `agents` schema in prompt and added `test_run_interview_validates_plan_before_interactive_review` |

## Diff Highlights (optional)

```python
# src/awd_builder/scaffold/interview.py
        if (approve or interactive_review) and plan["sop"].get("open_questions"):
            plan["sop"]["blueprint_approved"] = False

    validate_plan(plan)

    if isinstance(plan.get("sop"), dict) and (approve or interactive_review):
        review_blueprint(plan, input_fn=input_fn, output_fn=output_fn, approve=approve, target=target)
        validate_plan(plan)
```

## Tests Added or Updated

- `tests/scaffold/test_sop_interview.py::SopInterviewTests.test_build_sop_blueprint_prompt_enforces_no_invention_and_rationale` — asserts the prompt includes `agents:\n  - name:` and `description:` schema guidance.
- `tests/scaffold/test_sop_interview.py::SopInterviewTests.test_run_interview_validates_plan_before_interactive_review` — verifies `run_interview()` raises `WorkflowError` on an invalid `agents` entry before `review_blueprint()` prompts `input_fn`.

## Local Verification

- Commands run: `$env:PYTHONPATH="src"; python -m unittest tests/scaffold/test_sop_interview.py tests/cli/test_scaffold_sop.py tests/plan/test_sop_validation.py` → `Ran 17 tests in 0.084s` (`OK`).
- Manual checks: None.

## Deviations from Assessment

None.

## Follow-ups

- Run `/speckit-bug-test slug=blueprint-agents-validation` to verify the full test suite and close out the bug workflow.
