# Bug Verification: Phase A (P1) correctness, stale content, and canonical eval-creator

- **Slug**: phase-a-stale-fallback-skills
- **Tested**: 2026-12-19
- **Assessment**: ./assessment.md
- **Fix**: ./fix.md
- **Result**: verified

## Summary

The reproduction scenario (syncing a component, deleting its canonical source without re-syncing, and calling `load_canonical_components`) no longer treats the stale fallback skill as canonical, `eval-creator` is scaffolded to `.awd-builder/canonical/skills/eval-creator` with updated canonical paths in `SKILL.md`, and all 77 tests across the affected suites pass.

## Checks Performed

| Check | Command / Action | Result | Notes |
|-------|------------------|--------|-------|
| Reproduction (post-fix) | `uv run python -m unittest tests.evals.test_evals.EvalResultTests.test_stale_fallback_skill_of_deleted_component_is_not_canonical -v` | pass | Syncs with `pi`, deletes `planner.md`, verifies `awd-agent-planner` is detected and excluded. |
| New / updated tests | `uv run python -m unittest tests.evals.test_evals.EvalResultTests.test_stale_fallback_skill_of_deleted_component_is_not_canonical tests.test_package_data.PackageDataTests.test_bundled_resources_do_not_use_legacy_canonical_sources -v` | pass | Both new tests pass (`Ran 2 tests in 0.051s`). |
| Regression suite | `uv run python -m unittest tests/evals/test_evals.py tests/test_package_data.py tests/scaffold/test_scaffold_memory.py tests/sync/test_sync.py tests/plan/test_harness_plans.py` | pass | `Ran 77 tests in 3.146s`, `OK (skipped=2)`. |
| Lint / type-check | `uv run ruff check` | not-run | `ruff` is not installed in `.venv` (`program not found`). |

## Output Excerpts

```text
test_stale_fallback_skill_of_deleted_component_is_not_canonical (tests.evals.test_evals.EvalResultTests.test_stale_fallback_skill_of_deleted_component_is_not_canonical) ... ok
test_bundled_resources_do_not_use_legacy_canonical_sources (tests.test_package_data.PackageDataTests.test_bundled_resources_do_not_use_legacy_canonical_sources) ... ok

----------------------------------------------------------------------
Ran 2 tests in 0.051s

OK
```

```text
..............................................................ss..............
----------------------------------------------------------------------
Ran 77 tests in 3.146s

OK (skipped=2)
```

## Residual Risks

- `ruff check` was not run because `ruff` is absent from `.venv`.
- Existing projects that already have `eval-creator` in `.agents/skills/eval-creator` will receive the canonical copy on the next `scaffold`, while `DEFAULT_EXCLUDED_ROUTES` keeps `skill/eval-creator` excluded from normal harness sync.

## Recommendation

Close the bug — verified across the reproduction case and all 77 tests in the affected suites (`evals`, `package_data`, `scaffold`, `sync`, `plan`). Run `ruff check` in an environment with `dev` dependencies installed before merging `fix/phase-a-stale-fallback-skills`.
