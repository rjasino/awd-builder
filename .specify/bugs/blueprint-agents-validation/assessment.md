# Bug Assessment: Blueprint generation fails validation on `agents` entries after approval prompt

- **Slug**: blueprint-agents-validation
- **Created**: 2026-12-05T12:46:30+08:00
- **Source**: pasted text + screenshot
- **Verdict**: valid
- **Severity**: high

## Report (verbatim or summarized)

User reported: "it show this error during generation of blueprint."

Screenshot output:
```text
Approve this blueprint for backend generation? (accept/reject) [accept]:
accept
error: every entry in 'agents' needs a 'name' and a 'description'
```

## Symptom

During SOP-first blueprint generation (`scaffold interview`), the user is presented with the generated blueprint and prompted `Approve this blueprint for backend generation? (accept/reject) [accept]:`. After the user accepts, the command exits with `error: every entry in 'agents' needs a 'name' and a 'description'` instead of writing a valid `workflow-plan.yaml`.

## Reproduction

1. Run `awd-builder scaffold interview` with an SOP source (`sop_source_file` or `sop_sources`) and interactive review enabled (or `--approve`).
2. When the LLM generator produces top-level `agents` entries (or `skills`/`commands`/`scripts`) as plain name strings or mappings without a `description` (mirroring the `sop.steps[].mapping` example in the prompt), `review_blueprint()` displays the blueprint and prompts for approval.
3. Enter `accept` (or pass `--approve`).
4. `validate_plan(plan)` runs after `review_blueprint()` and raises `WorkflowError: every entry in 'agents' needs a 'name' and a 'description'`.

## Suspected Code Paths

- `src/awd_builder/scaffold/prompts.py:77-138` (`build_sop_blueprint_prompt`) — The `Required top-level YAML structure:` block only shows `name`, `generator`, `harnesses`, `model`, and `sop` (where `sop.steps[].mapping.agents` contains string names `[<agent-name>]`). It omits top-level `agents`, `skills`, `commands`, `scripts`, and `gates` schemas and does not state that top-level component entries must be mappings with `name` and `description`.
- `src/awd_builder/plan/validation.py:67-73` (`validate_plan`) — Requires every entry in `ITEM_KINDS` (`agents`, `skills`, `commands`) to be a `dict` with truthy `name` and `description`, raising `WorkflowError(f"every entry in '{kind}' needs a 'name' and a 'description'")` otherwise.
- `src/awd_builder/scaffold/interview.py:402-411` (`run_interview`) — Calls `review_blueprint(...)` at line 408 *before* `validate_plan(plan)` at line 410, causing the user to review and accept (and potentially answer `open_questions`) on an invalid plan before validation rejects it.

## Root Cause Hypothesis

There are two interacting issues with high confidence:
1. **Underspecified blueprint prompt**: `build_sop_blueprint_prompt()` in `src/awd_builder/scaffold/prompts.py` shows `mapping.agents: [<agent-name>]` inside `sop.steps[]` without showing or specifying the required top-level `agents`, `skills`, `commands`, `scripts`, and `gates` structures. Because of this, the generator LLM frequently emits string items or incomplete mappings in top-level `agents` (or other component lists), which fail `validate_plan()`.
2. **Late validation order**: `run_interview()` in `src/awd_builder/scaffold/interview.py` runs `review_blueprint()` before `validate_plan()`, so schema errors in the LLM output are only surfaced after the user has already reviewed and accepted the blueprint.

## Proposed Remediation

**Preferred**:
1. Update `build_sop_blueprint_prompt()` in `src/awd_builder/scaffold/prompts.py` to explicitly document the top-level `agents`, `skills`, `commands`, `scripts`, and `gates` YAML structures (showing `name`, `description`, `instructions`/`runtime`/`kind`, and `sop_steps`) and state that every entry in top-level `agents`, `skills`, `commands`, and `scripts` must be a mapping with a kebab-case `name` and non-empty `description` (distinct from `sop.steps[].mapping`, which uses name strings).
2. Update `run_interview()` in `src/awd_builder/scaffold/interview.py` to validate the generated plan (`validate_plan(plan)`) *before* calling `review_blueprint(...)`, and re-validate after `review_blueprint(...)`. Note: if `approve` or `interactive_review` is set and `plan["sop"].get("open_questions")` is non-empty, ensure `plan["sop"]["blueprint_approved"]` is `False` prior to the initial `validate_plan(plan)` call so `check_sop()` does not prematurely reject unanswered `open_questions` before `review_blueprint()` can prompt the user for them.

**Alternatives**:
- Add normalization/auto-repair in `run_interview()` to coerce string entries in `agents`/`skills`/`commands` into `{name: ..., description: ...}` dicts. Trade-off: hides malformed LLM output and invents placeholder descriptions, whereas fixing the prompt + validating early keeps generated plans accurate and fails fast.

**Files likely to change**:
- `src/awd_builder/scaffold/prompts.py`
- `src/awd_builder/scaffold/interview.py`
- `tests/scaffold/test_sop_interview.py`

**Tests to add or update**:
- Assert `build_sop_blueprint_prompt()` includes top-level `agents`/`skills`/`commands`/`scripts`/`gates` schema guidance and `description` requirement.
- Assert `run_interview()` validates the plan before `review_blueprint()` prompts the user (e.g., an invalid `agents` entry raises `WorkflowError` without invoking `input_fn`).

## Risks & Considerations

- Moving `validate_plan(plan)` before `review_blueprint()` must account for `sop.open_questions` when `blueprint_approved` is `True` in raw LLM output, otherwise `check_sop()` would raise before `review_blueprint()` can collect answers.
- Expanding `build_sop_blueprint_prompt()` slightly increases prompt token length, which is minimal and well within generator limits.

## Open Questions

- None.
