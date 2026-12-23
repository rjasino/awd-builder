# awd-builder: Improvement Opportunities (aligned to v0.5.4)

Companion to [architecture.md](architecture.md). This backlog was re-validated against the code at version `0.5.4` (commit `149daeb`). The original notes were written at `0.2.2`; since then `lib.py`, `sync.py`, `evals.py` and `scaffold.py` were split into packages (`cli/`, `core/`, `plan/`, `scaffold/`, `sync/`, `evals/`), and several findings were fixed or became obsolete.

Priority: **P1** = incorrect or misleading today, **P2** = structural debt, **P3** = polish.
Status: **Open**, **Partial**, **Done** (kept for history, nothing to do), **Dropped**.

---

## 1. Status of the original findings

| # | Original finding | Status | Notes |
| --- | --- | --- | --- |
| 1 | Dead branch in fallback-skill detection | **Open (P1)** | Moved to `evals/components.py:47` (`generated_fallback_skill_names`). The manifest loop is still dead (`parts[:2] == CANONICAL_SKILLS.parts`, `len(parts) == 4`). Fallbacks of deleted agents/commands are still missed. |
| 2 | README / bundled docs use old `.agents/...` canonical paths | **Partial (P1)** | README is fixed (remaining `.agents/` mentions are correct output paths). Still stale: `resources/skills/eval-creator/SKILL.md` lines 15 and 20, and a comment in `resources/templates/workflow-plan.template.yaml:39` (verify wording). |
| 3 | Package docstring / README harness list outdated | **Partial (P2)** | `__init__.py` still says "Claude Code and OpenCode". `pyproject.toml` description is current (adds Cursor, Pi, Copilot). README prerequisites no longer have the old wording. |
| 4 | `docs/` in `.gitignore` | **Done** | `.gitignore` now ignores only `.agents` and `.specify/*`. |
| 5 | `enhance`/`scaffold` write to real project with only a prompt-level guard | **Partial (P2)** | `enhance` now shows a diff and asks before writing the blueprint/plan. `scaffold` generation (`scaffold/workflow.py`, `AGENT_TIMEOUT=900`) still runs with `write=True` in the real directory without a post-run changed-files check. `reconcile.py` uses a temp dir only for part of the flow. |
| 6 | `supported_integrations` parses a box-drawing table by regex | **Open (P3)** | `scaffold/app.py:136` still uses `INTEGRATION_ROW`. It returns an empty list silently, so the error message lists no supported keys. |
| 7 | Route exclusion checked twice per component | **Open (P3)** | `evals/components.py:83-101` still checks stem and frontmatter name separately. |

## 2. Dead or redundant code (re-verified)

| Item | Status | Location |
| --- | --- | --- |
| `EXTERNAL_SKILLS` alias | Open | `scaffold/workflow.py:45`, re-exported in `scaffold/__init__.py` |
| `item_path(kind, name, tool)` unused `tool` | Open | `scaffold/prompts.py:26` |
| `build_prompt(..., tool_name=None)` unused | Open | `scaffold/prompts.py:114` |
| `AGENT_FORMAT_HINTS` single-key dict | Open | `scaffold/prompts.py:15` |
| `is_eval_route_excluded` alias of `is_route_excluded` | Open | `plan/exclusions.py:118`, used in `evals/` |
| `run_codex_eval` duplicates Codex branch of `run_agent` | Open | `core/process.py:145`, `evals/runner.py:58` |
| `run_agent` falls through to OpenCode for unknown tools | Open | `core/process.py:55-125` |
| `TOOLS[codex/antigravity]` reuse legacy `.agents/*` dirs | Open (verify) | `core/constants.py` |
| New: `lib.py`, `app.py`, `overrides.py`, `switch.py`, `enhance.py` are re-export shims (`sync/__init__.py` re-exports private names `_markdown_parts`, `_load_manifest`, `_component_name`) | Open | top-level shims |

## 3. Structural proposals: what is done and what remains

| Area | Status |
| --- | --- |
| 3.1 Split oversized modules | **Mostly done.** `evals/`, `sync/`, `core/`, `plan/` exist. Largest now: `scaffold/interview.py` (446), `scaffold/scripts.py` (447), `scaffold/enhance.py` (443), `evals/workflows.py` (396), `plan/validation.py` (367). Remaining: drop shims (see §2), make sync helpers public. |
| 3.2 Harness adapters | **Open.** `sync/outputs.py` still branches on harness name; `AGENTS_DIR_HARNESSES`, `HARNESS_HINTS`, `HARNESS_ALIASES` etc. are still hand-maintained. `core/harnesses.py` and `sync/capabilities.py` are a partial step. |
| 3.3 Typed `Component` model | **Open.** No dataclasses in the package; components are still dicts re-parsed per call. |
| 3.4 Plan handling | **Open.** App vs workflow plan still chosen by file name `== APP_PLAN_FILE` in `cli/commands/sync.py:24`, `cli/commands/switch.py:33`, `sync/__init__.py:34`. `plan["model"]` still means generator model. `plan/loader.py` exists but has no normalized `Plan` object. |
| 3.5 Reporter / logging | **Open.** Direct `print`; `evals/runner.py:142` still uses `redirect_stdout`. |
| 3.6 Error handling | **Open.** `except WorkflowError` repeated ~7 times in `cli/commands/*` plus `scaffold/__init__.py`, `evals/workflows.py`, `app.py`. |
| 3.7 Robustness | Antigravity prompt via argv: **Done** (now stdin `stream-json`). `uv` auto-install via `irm | iex` / `curl | sh`: **Open** (`scaffold/app.py:26,120`, no confirmation flag). Sequential scaffold generation: **Open** (`scaffold/workflow.py:68,138`). |

## 4. Test and tooling gaps

- Suite is now 35 test files in `tests/{cli,core,evals,plan,scaffold,sync}`. (Original count of 99 tests is outdated; re-run `python -m unittest discover -s tests` to get the current number.)
- **Done:** ruff configured in `pyproject.toml` (`[tool.ruff]`, dev dependency); entrypoint tests (`cli/test_entrypoints.py`); `scaffold/test_app.py` exists.
- **Open:** regression test for stale fallback skill of a removed component; `validate_plan` negative cases for `folders` and duplicate names; `ensure_gitignore_rules` variants (CRLF, no leading slash); Spec Kit table parser edge cases; `scripts/install.py` untested; no type checking (mypy/pyright) config; ruff has no `select` rules beyond defaults and target is `py39`.

---

## 5. Itemized to-do list

Do these in order; run `python -m unittest discover -s tests` and `ruff check` after each.

### Phase A: correctness and stale content (P1)
- [x] **A1.** Fix `generated_fallback_skill_names` in `evals/components.py`: derive names from manifest entries under `.agents/skills/awd-agent-*` / `awd-command-*` (path parts `[.agents, skills, <name>, SKILL.md]`), not `CANONICAL_SKILLS`.
- [x] **A2.** Add regression test in `tests/evals/test_evals.py`: manifest lists a fallback for a deleted agent/command; it must not be treated as canonical skill.
- [x] **A3.** Update `src/awd_builder/resources/skills/eval-creator/SKILL.md` (lines 15, 20) to `.awd-builder/canonical/{agents,skills,commands}`; verified `src/awd_builder/resources/templates/workflow-plan.template.yaml:39` is already correct (output path).
- [x] **A4.** Add a test in `tests/test_package_data.py` that fails if bundled resources reference legacy `.agents/agents|commands` as canonical sources.

### Phase B: wording and dead code (P2/P3), implemented in 69890f2
- [x] **B1.** Update `__init__.py` docstring to the full harness list (ideally built from `core/constants.py`).
- [x] **B2.** Remove `EXTERNAL_SKILLS`, `AGENT_FORMAT_HINTS` dict (use a string constant), and unused `tool`/`tool_name` parameters in `scaffold/prompts.py`; update callers and `scaffold/__init__.py` exports.
- [x] **B3.** Replace `is_eval_route_excluded` with `is_route_excluded`; remove from `lib.py`.
- [x] **B4.** Remove `run_codex_eval`; call `run_agent(..., write=False, model=None)` from `evals/runner.py`; confirm the resulting Codex command matches (add a test).
- [x] **B5.** Make `run_agent` raise on unknown tool names instead of falling through to OpenCode.
- [x] **B6.** Add helper `component_routes(kind, path)` and use it in `evals/components.py` and `sync/`.
- [x] **B7.** Decide whether to keep top-level shims (`lib.py`, `app.py`, `overrides.py`, `switch.py`, `enhance.py`); if removing, migrate imports and tests, and expose `markdown_parts`, `component_name`, `load_manifest` publicly instead of the underscore aliases.

### Phase C: safety and robustness (P2), implemented in 1d4c014 (C4 optional, still open)
- [x] **C1.** `scaffold`: snapshot the tree before/after each generator call (or generate in a temp workspace and copy back the target file); fail or warn if files outside the expected path changed.
- [x] **C2.** Gate automatic `uv` installation behind a flag or confirmation (`scaffold/app.py`); keep `--dry-run` text.
- [x] **C3.** `supported_integrations`: raises a clear error when zero rows parse (done). Machine-readable output was not adopted; the box-drawing regex parser remains.
- [ ] **C4.** (Optional) Generate independent components concurrently in `scaffold/workflow.py` with a worker limit and ordered output (requires isolating `_snapshot_tree` per worker or checking combined expected paths at batch end).

### Phase D: structural refactors (P2, larger)
- [x] **D1.** Introduce a `Component` dataclass and one shared `load_canonical_components(target)` used by `sync`, `evals`, `overrides`, `enhance`.
- [x] **D2.** Harness adapter interface; derive `AGENTS_DIR_HARNESSES`, `HARNESS_HINTS`, aliases and Spec Kit mapping from adapter metadata; migrate one harness at a time.
- [x] **D3.** Plan normalization: single loader returning a normalized `Plan` (kind, harnesses, exclusions, generator); stop selecting plan type by file name; isolate legacy `tool`/`integration` handling.
- [x] **D4.** Rename plan `model` to `generator_model` with backward compatibility (note `evals/report.py` and `evals/workflows.py` already emit `generator_model`).
- [x] **D5.** Single error-handling dispatcher in `cli/main.py` replacing repeated `except WorkflowError` blocks.
- [x] **D6.** Small reporter (`info`/`warn`/`step`) to replace `print` and the `redirect_stdout` hack in `evals/runner.py`.
- [ ] **D7.** *(Deferred — out of scope for Phase D)* Break up the largest scaffold modules (`interview.py`: 403 lines, `scripts.py`: 391 lines, `enhance.py`: 407 lines) only if they keep growing.

### Phase E: tests and tooling (P3)
- [x] **E1.** Add missing tests: `validate_plan` folders (absolute, `..`) and duplicate names across kinds; `ensure_gitignore_rules` CRLF/no-slash variants; integration-table parser; `scripts/install.py`.
- [x] **E2.** Add pytest/mypy (or pyright) settings to `pyproject.toml`; extend ruff `select` (e.g. `E,F,I,B,UP`).
- [x] **E3.** Update [architecture.md](architecture.md) after Phases B and D so its "Where to change things" section matches the new layout.

---

## 6. Notes on verification

Verified by reading and grepping the `0.5.4` tree. Not re-verified: `TOOLS[...]` legacy directory usage, the exact wording of the template comment (A3), and the current passing test count (the test run was started but its summary was not captured).
