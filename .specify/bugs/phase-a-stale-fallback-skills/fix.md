# Bug Fix: Phase A (P1) correctness, stale content, and canonical eval-creator

- **Slug**: phase-a-stale-fallback-skills
- **Fixed**: 2026-12-19
- **Assessment**: ./assessment.md
- **Status**: applied

## Summary

Fixed `generated_fallback_skill_names` to match sync manifest entries under `.agents/skills` (`FALLBACK_SKILLS_DIR = LEGACY_CANONICAL_SKILLS`), updated `eval-creator/SKILL.md` to reference `.awd-builder/canonical/{agents,skills,commands}`, installed `eval-creator` as a canonical skill during `scaffold`, and added regression tests for stale fallback skills, canonical `eval-creator` scaffolding, and bundled resource paths.

## Changes

| File | Change | Notes |
|------|--------|-------|
| `src/awd_builder/evals/components.py` | modified | Added `FALLBACK_SKILLS_DIR = LEGACY_CANONICAL_SKILLS`, normalized manifest relative separators, and matched `parts[:2] == FALLBACK_SKILLS_DIR.parts` in `generated_fallback_skill_names`. |
| `src/awd_builder/resources/skills/eval-creator/SKILL.md` | modified | Updated lines 15 and 20 from `.agents/{agents,skills,commands}` to `.awd-builder/canonical/{agents,skills,commands}`. |
| `src/awd_builder/core/constants.py` | modified | Added `EVAL_CREATOR_SKILL_NAME = "eval-creator"` and used it for `EVAL_CREATOR_DIR` and `DEFAULT_EXCLUDED_ROUTES`. |
| `src/awd_builder/lib.py` | modified | Re-exported `EVAL_CREATOR_SKILL_NAME`. |
| `src/awd_builder/scaffold/workflow.py` | modified | Installed `eval-creator` into `target / CANONICAL_SKILLS / EVAL_CREATOR_SKILL_NAME` instead of `target / tool["skills_dir"] / "eval-creator"`. |
| `tests/evals/test_evals.py` | modified | Added `test_stale_fallback_skill_of_deleted_component_is_not_canonical`. |
| `tests/test_package_data.py` | modified | Added `test_bundled_resources_do_not_use_legacy_canonical_sources`. |
| `tests/scaffold/test_scaffold_memory.py` | modified | Updated `eval-creator` path expectation to `CANONICAL_SKILLS / "eval-creator" / "SKILL.md"` and asserted canonical installation. |
| `docs/improvement-opportunities.md` | modified | Marked A1–A4 done and noted `workflow-plan.template.yaml:39` was verified as already correct. |

## Tests Added or Updated

- `tests/evals/test_evals.py::EvalResultTests.test_stale_fallback_skill_of_deleted_component_is_not_canonical` — verifies a synced fallback skill (`awd-agent-planner`) whose canonical source was deleted is still recognized by `generated_fallback_skill_names` and excluded from `load_canonical_components`.
- `tests/test_package_data.py::PackageDataTests.test_bundled_resources_do_not_use_legacy_canonical_sources` — scans bundled resources and fails if `.agents/agents` or `.agents/commands` appears without `"legacy"` context.
- `tests/scaffold/test_scaffold_memory.py` — verifies `scaffold` installs `eval-creator` into `.awd-builder/canonical/skills/eval-creator/SKILL.md` and not `.agents/skills/eval-creator`.

## Local Verification

- Commands run: `uv run python -m unittest tests/evals/test_evals.py tests/test_package_data.py tests/scaffold/test_scaffold_memory.py tests/sync/test_sync.py` → `Ran 63 tests in 3.253s`, `OK (skipped=2)`.
- Note: `uv run ruff check` could not run because `ruff` is not installed in the `.venv` (`program not found`).
- Note: An earlier full `uv run python -m unittest discover -s tests` run had pre-existing/unrelated failures/errors (e.g. oversized modules check), not caused by Phase A changes.

## Deviations from Assessment

- `src/awd_builder/evals/workflows.py` was left unchanged: it already calls `populate_eval_workspace(..., include_routes=("skill/eval-creator",))` and falls back to `shutil.copytree(EVAL_CREATOR_DIR, eval_creator_dst)` only if the canonical copy is absent.
- `DEFAULT_EXCLUDED_ROUTES` retains `skill/eval-creator` so `eval-creator` stays excluded from normal harness sync and routing evals (verified by `tests/sync/test_sync.py::test_sync_creates_missing_plan_folders_and_excludes_helper_skills_by_default`), while `evals init` explicitly includes it via `include_routes`.

## Follow-ups

- Run `ruff check` once `ruff` is installed in the environment.
- Run `/speckit-bug-test slug=phase-a-stale-fallback-skills` to validate the fix.
