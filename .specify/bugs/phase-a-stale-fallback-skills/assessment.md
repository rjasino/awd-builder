# Bug Assessment: Phase A (P1) correctness and stale content

- **Slug**: phase-a-stale-fallback-skills
- **Created**: 2026-12-19
- **Source**: pasted text / file `docs/improvement-opportunities.md` (§5 "Phase A", items A1-A4; "Phase 1" interpreted as Phase A)
- **Verdict**: valid (A1, A2, A3 partly, A4 as a test gap)
- **Severity**: medium

## Report (summarized)

- A1: `generated_fallback_skill_names` in `evals/components.py` derives names from manifest entries using `CANONICAL_SKILLS`, so the manifest loop never matches. Fallbacks of deleted agents/commands are missed.
- A2: add a regression test for that case.
- A3: update `resources/skills/eval-creator/SKILL.md` (lines 15, 20) to `.awd-builder/canonical/...`; check the comment at `workflow-plan.template.yaml:39`.
- A4: add a test in `tests/test_package_data.py` that bundled resources do not reference legacy `.agents/agents|commands` as canonical sources.

## Symptom

An eval inventory/workspace can treat a stale sync-generated `awd-agent-*` / `awd-command-*` fallback skill as a real canonical skill once its source agent/command has been deleted. The bundled eval-creator skill tells the model to read canonical components from legacy `.agents/...` paths.

## Reproduction

1. Sync a project with agent `foo` (this generates the `.agents/skills/awd-agent-foo/SKILL.md` fallback and records it in the sync manifest).
2. Delete `.awd-builder/canonical/agents/foo.md` without re-syncing.
3. Call `load_canonical_components(target)`. The stale `awd-agent-foo` skill is loaded as a canonical skill (expected: excluded).
   [NEEDS CLARIFICATION: confirm the manifest's relative-path format (`.agents/skills/<name>/SKILL.md`) and that fallbacks are written there for all harnesses, with a quick test.]

## Suspected Code Paths

- `src/awd_builder/evals/components.py:47-72` (`generated_fallback_skill_names`). The condition `parts[:2] == CANONICAL_SKILLS.parts` compares against `(".awd-builder", "canonical")`, but `len(parts) == 4` needs `[.agents, skills, name, SKILL.md]`. The two can never both hold, so the loop is dead. The second loop only covers sources that still exist.
- `src/awd_builder/core/constants.py:28-37`: `CANONICAL_SKILLS = .awd-builder/canonical/skills`. `LEGACY_CANONICAL_SKILLS = .agents/skills` is the matching fallback output dir.
- Callers: `evals/components.py:110` and `:168` (`fallback_skill_names` filters inventory and workspace copy).
- `src/awd_builder/resources/skills/eval-creator/SKILL.md:15,20`: stale `.agents/agents|skills|commands` paths. Note the doc's `resources/...` path is really under `src/awd_builder/`.
- `src/awd_builder/resources/templates/workflow-plan.template.yaml:39`: "Skills use the Agent Skills standard in .agents/skills wherever the harness supports it". This is correct output-path wording, so **no change needed**. Lines 34, 89, 103, 113 already use `.awd-builder/canonical`.
- `tests/test_package_data.py` has no legacy-path check. `tests/evals/test_evals.py:398` covers only fallbacks whose source still exists.

## Root Cause Hypothesis

When the canonical layout moved from `.agents/` to `.awd-builder/canonical/`, the manifest check kept `CANONICAL_SKILLS`, although the manifest records fallback output paths under `.agents/skills`. Confidence: high for the mismatch (visible in code). Medium for runtime impact until the manifest format is confirmed.

## Proposed Remediation

**Preferred**:
- A1: match manifest entries against `Path(".agents/skills").parts` (use `LEGACY_CANONICAL_SKILLS`, or better a new named constant such as `FALLBACK_SKILLS_DIR`). Keep the `awd-agent-`/`awd-command-` prefix check and `len == 4`.
- A2: add a test in `tests/evals/test_evals.py` near line 398: write a manifest listing `.agents/skills/awd-agent-gone/SKILL.md`, no source agent, and assert the name is returned and excluded from the inventory.
- A3: edit only `eval-creator/SKILL.md` lines 15 and 20 to `.awd-builder/canonical/{agents,skills,commands}`. Leave the template comment unchanged. Update the doc to say A3's template part was verified as correct.
- A4: in `tests/test_package_data.py`, scan bundled `resources/**` text and fail on `.agents/agents` or `.agents/commands` (and `.agents/skills` as a canonical *source*). Allow-list legitimate output-path mentions such as template line 39 and the plan's legacy-migration comment at line 56. A narrow regex avoids false positives.

**Alternatives**:
- For A4, assert on specific files only (simpler, but weaker).

**Files likely to change**:
- `src/awd_builder/evals/components.py`
- `src/awd_builder/core/constants.py` (optional new constant)
- `src/awd_builder/resources/skills/eval-creator/SKILL.md`
- `tests/evals/test_evals.py`
- `tests/test_package_data.py`
- `docs/improvement-opportunities.md` (mark A1-A4 done, fix paths and the A3 template note)

**Tests to add or update**:
- A2 regression above.
- A4 legacy-path guard.
- Run `python -m unittest discover -s tests` and `ruff check`.

## Risks & Considerations

- Over-matching: only names with the `awd-agent-`/`awd-command-` prefix are treated as fallbacks, so user skills are safe. A user skill that happens to start with `awd-agent-` would already be affected today.
- The A4 guard may flag legitimate legacy-migration text, so it needs an allow-list.
- Low blast radius: this affects the eval inventory only, with no data risk.

## Open Questions (resolved)

- "Phase 1" = Phase A. **Confirmed by user.**
- eval-creator should be a **canonical** skill, like `workflow-memory` and `workflow-trace`. **Confirmed by user.** This expands the scope (see A5).

## Scope Addition: A5, make eval-creator a canonical skill

**Finding:** `workflow-memory` and `workflow-trace` are installed to `target/CANONICAL_SKILLS/<name>` (`scaffold/memory.py:48`, `scaffold/workflow.py:127`). `eval-creator` is not. `scaffold/workflow.py:~113-119` copies it into `target / tool["skills_dir"] / "eval-creator"` (the legacy `.agents/skills` path for codex/antigravity, or a harness dir) and skips canonical. In `evals/workflows.py:104-107`, the temp workspace is populated with `include_routes=("skill/eval-creator",)` and a fallback `copytree` into `TOOLS[generator]["skills_dir"]`.

**Remediation (preferred):**
- Add `EVAL_CREATOR_SKILL_NAME = "eval-creator"` to `core/constants.py` (re-export it in `lib.py`, like `MEMORY_SKILL_NAME`).
- In `scaffold/workflow.py`, replace the "Local skill: eval-creator" step with `copy_missing_files(EVAL_CREATOR_DIR, target / CANONICAL_SKILLS / EVAL_CREATOR_SKILL_NAME)` and keep the dry-run text. The next sync then propagates it to harnesses, as with memory and trace.
- Keep `DEFAULT_EXCLUDED_ROUTES = ("skill/eval-creator",)` so it is excluded from routing evals and sync-by-route. Check that sync still excludes the skill if that exclusion also applies to sync (`plan/exclusions.py:49`). [NEEDS CLARIFICATION: should eval-creator be synced to harnesses? It must be, to be usable by the agent; if the default exclusion blocks sync, the exclusion scope needs review.]
- The `evals/workflows.py` temp workspace now picks it up from canonical via `include_routes`. Keep the `copytree` fallback only if the canonical copy is absent.
- Update `eval-creator/SKILL.md` lines 15 and 20 to `.awd-builder/canonical/{agents,skills,commands}` (A3).

**Extra files:** `src/awd_builder/core/constants.py`, `src/awd_builder/lib.py`, `src/awd_builder/scaffold/workflow.py`, `src/awd_builder/evals/workflows.py`, `tests/scaffold/*` (assert eval-creator lands in `.awd-builder/canonical/skills/eval-creator`, dry-run output, existing files kept).

**Risks:** existing projects have `eval-creator` in `.agents/skills`. The canonical copy is added on the next scaffold, and sync may then duplicate or overwrite the legacy copy. Check manifest/ownership behavior and migration, as was done for memory.