# Bug Fix: Phase B Wording and Dead Code Cleanup

- **Slug**: phase-b-cleanup
- **Fixed**: 2026-12-19T17:48:30+08:00
- **Assessment**: ./assessment.md
- **Status**: applied

## Summary

Applied all seven Phase B cleanup items (B1–B7): updated the package docstring, removed dead aliases/parameters in `scaffold/prompts.py` and `scaffold/workflow.py`, replaced `is_eval_route_excluded` with `is_route_excluded`, removed `run_codex_eval` in favor of `run_agent("codex", ..., write=False, model=None)`, made `run_agent` raise `WorkflowError` on unknown tool names, extracted `component_routes(kind, path)`, exposed `component_name`/`component_routes`/`load_manifest`/`markdown_parts` publicly in `sync/__init__.py`, and removed the five top-level re-export shims after migrating all internal and test imports.

## Changes

| File | Change | Notes |
|------|--------|-------|
| `src/awd_builder/__init__.py` | modified | Updated docstring to list all 7 supported harnesses (B1) |
| `src/awd_builder/scaffold/prompts.py` | modified | Replaced `AGENT_FORMAT_HINTS` dict with `CANONICAL_AGENT_FORMAT_HINT`; removed `tool`/`tool_name` params from `item_path` and `build_prompt` (B2) |
| `src/awd_builder/scaffold/workflow.py` | modified | Removed `EXTERNAL_SKILLS` alias and `generator` arg to `build_prompt` (B2) |
| `src/awd_builder/scaffold/reconcile.py` | modified | Removed `generator` arg to `build_prompt` (B2) |
| `src/awd_builder/scaffold/__init__.py` | modified | Updated exports (`CANONICAL_AGENT_FORMAT_HINT`, removed `EXTERNAL_SKILLS` and `AGENT_FORMAT_HINTS`) (B2) |
| `src/awd_builder/plan/exclusions.py` | modified | Removed `is_eval_route_excluded` (B3) |
| `src/awd_builder/core/process.py` | modified | Removed `run_codex_eval` (B4); made `run_agent` explicitly match `"opencode"` and raise `WorkflowError` on unknown tools (B5) |
| `src/awd_builder/evals/runner.py` | modified | Replaced `run_codex_eval` with `run_agent` (B4) and `is_eval_route_excluded` with `is_route_excluded` (B3) |
| `src/awd_builder/sync/markdown.py` | modified | Added `component_routes(kind, path)` helper (B6) |
| `src/awd_builder/sync/outputs.py` | modified | Updated `is_component_excluded` to use `component_routes` (B6) |
| `src/awd_builder/evals/components.py` | modified | Switched to `is_route_excluded` (B3) and `component_routes` (B6) |
| `src/awd_builder/sync/__init__.py` | modified | Replaced `_component_name`/`_load_manifest`/`_markdown_parts` with public exports; changed `..app` import to `..scaffold.app` (B7) |
| `src/awd_builder/{lib,app,overrides,switch,enhance}.py` | removed | Removed top-level backward-compatibility shims (B7) |
| `tests/core/test_lib.py` | modified | Migrated imports from `lib`; updated Codex test to call `run_agent("codex", ..., write=False, timeout=30, model=None)`; added `test_run_agent_raises_on_unknown_tool` |
| `tests/evals/test_evals.py` | modified | Migrated imports from `lib`; updated mock target to `awd_builder.evals.runner.run_agent` |
| `tests/plan/test_harness_plans.py` | modified | Migrated imports from `lib` |
| `tests/scaffold/test_app.py` | modified | Migrated imports from `app` and `lib` |
| `tests/scaffold/test_scaffold_memory.py` | modified | Migrated imports from `lib`; removed `tool_name` args to `build_prompt` |
| `tests/sync/test_enhance.py` | modified | Migrated imports from `awd_builder.enhance` and `awd_builder.lib` to `cli.commands.enhance` and `sync.enhance` |
| `tests/sync/test_golden_outputs.py` | modified | Migrated imports from `lib` |
| `tests/sync/test_sync.py` | modified | Migrated imports from `lib`; added `test_component_routes_yields_stem_and_frontmatter_name` |
| `tests/test_package_data.py` | modified | Migrated imports from `lib` |

## Tests Added or Updated

- `tests/core/test_lib.py::RunAgentTests.test_codex_eval_uses_read_only_non_interactive_exec` — updated to call `run_agent("codex", prompt, cwd, write=False, timeout=30, model=None)` and verify the exact Codex CLI arguments.
- `tests/core/test_lib.py::RunAgentTests.test_run_agent_raises_on_unknown_tool` — verifies `run_agent("unknown-tool", ...)` raises `WorkflowError`.
- `tests/sync/test_sync.py::SyncTests.test_component_routes_yields_stem_and_frontmatter_name` — verifies `component_routes` yields stem and frontmatter name routes for agents/commands and skill ID routes for skills.
- `tests/evals/test_evals.py::EvalResultTests.test_codex_fallback_skill_route_is_normalized_to_canonical_command` — updated patch target from `run_codex_eval` to `run_agent`.

## Local Verification

- Commands run: `.venv\Scripts\python.exe -m unittest discover -s tests` → `Ran 246 tests in 15.385s`, `FAILED (failures=2, errors=8, skipped=3)`. All Phase B-affected tests and both newly added tests passed; the 2 failures (`tests/test_structure.py`: `test_no_cross_module_private_imports` on `plan/loader.py`, `test_no_module_exceeds_max_code_lines` on `scaffold/enhance.py` and `scaffold/interview.py`) and 8 errors (`tests/scaffold/test_script_runtime.py`: Windows `OSError: [WinError 1314]` on `symlink_to`) were pre-existing in the baseline run (`244 tests`, `failures=2, errors=8, skipped=3`).
- `ruff check` → not run (`ruff` executable / module not installed in `.venv`).

## Deviations from Assessment

- None. Resolved the two open questions with user confirmation before editing: removed the 5 top-level shims (B7) and raised `WorkflowError` on unknown tool names in `run_agent` (B5).

## Follow-ups

- Mark items `B1`–`B7` as completed (`[x]`) in `docs/improvement-opportunities.md`.
- Run `ruff check` in an environment where `ruff` is installed.
