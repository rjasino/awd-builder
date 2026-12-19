# Bug Assessment: Phase B Wording and Dead Code Cleanup

- **Slug**: phase-b-cleanup
- **Created**: 2026-12-19T17:40:00+08:00
- **Source**: [docs/improvement-opportunities.md](../../../docs/improvement-opportunities.md) (Phase B: B1–B7)
- **Verdict**: valid
- **Severity**: medium

## Report (summarized)

From `docs/improvement-opportunities.md` §5 Phase B (P2/P3):

- **B1.** Update `__init__.py` docstring to the full harness list (ideally built from `core/constants.py`).
- **B2.** Remove `EXTERNAL_SKILLS`, `AGENT_FORMAT_HINTS` dict (use a string constant), and unused `tool`/`tool_name` parameters in `scaffold/prompts.py`; update callers and `scaffold/__init__.py` exports.
- **B3.** Replace `is_eval_route_excluded` with `is_route_excluded`; remove from `lib.py`.
- **B4.** Remove `run_codex_eval`; call `run_agent(..., write=False, model=None)` from `evals/runner.py`; confirm the resulting Codex command matches (add a test).
- **B5.** Make `run_agent` raise on unknown tool names instead of falling through to OpenCode.
- **B6.** Add helper `component_routes(kind, path)` and use it in `evals/components.py` and `sync/`.
- **B7.** Decide whether to keep top-level shims (`lib.py`, `app.py`, `overrides.py`, `switch.py`, `enhance.py`); if removing, migrate imports and tests, and expose `markdown_parts`, `component_name`, `load_manifest` publicly instead of the underscore aliases.

## Symptom

The codebase retains outdated package-level documentation (`__init__.py` only mentions Claude Code and OpenCode), dead/redundant wrappers and parameters (`EXTERNAL_SKILLS`, `AGENT_FORMAT_HINTS`, `tool`/`tool_name` in `scaffold/prompts.py`, `is_eval_route_excluded`, `run_codex_eval`), duplicated route-exclusion checks across `evals/components.py` and `sync/outputs.py`, backward-compatibility shims (`lib.py`, `app.py`, `overrides.py`, `switch.py`, `enhance.py`) with private underscore re-exports in `sync/__init__.py`, and an implicit OpenCode fallthrough in `run_agent` for unknown tool names.

## Reproduction

Inspect the cited files directly in the repository:
1. Read `src/awd_builder/__init__.py:1` vs `src/awd_builder/core/constants.py:117-125`.
2. Search for `EXTERNAL_SKILLS`, `AGENT_FORMAT_HINTS`, `item_path`, `build_prompt`, `is_eval_route_excluded`, `run_codex_eval`, and top-level shim imports across `src/` and `tests/`.
3. Inspect `src/awd_builder/core/process.py:55-123` for `run_agent` control flow.

## Suspected Code Paths

- `src/awd_builder/__init__.py:1` — Docstring still reads `"Scaffold Claude Code and OpenCode workflows, including private workflow memory."`, omitting Codex, GitHub Copilot, Pi, Cursor, and Antigravity (`HARNESS_NAMES` / `WORKFLOW_HARNESS_NAMES` in `src/awd_builder/core/constants.py:117-125`).
- `src/awd_builder/scaffold/workflow.py:46` & `src/awd_builder/scaffold/__init__.py:13,72` — `EXTERNAL_SKILLS = DEFAULT_EXTERNAL_SKILLS` redundant alias.
- `src/awd_builder/scaffold/prompts.py:15-20,26,114,122,140` & `src/awd_builder/scaffold/__init__.py:12,70` — `AGENT_FORMAT_HINTS` is a single-key `{"canonical": ...}` dict; `item_path(kind, name, tool)` ignores `tool`; `build_prompt(kind, item, tool_name=None, ...)` ignores `tool_name` and passes `None` to `item_path`. Positional caller exists in `tests/scaffold/test_scaffold_memory.py:107`.
- `src/awd_builder/plan/exclusions.py:118-120` — `is_eval_route_excluded` is an exact wrapper around `is_route_excluded`, used in `src/awd_builder/evals/components.py:19,87,91,101,105,121,180`, `src/awd_builder/evals/runner.py:19,87,121`, and `src/awd_builder/lib.py:62,119`.
- `src/awd_builder/core/process.py:145-157` — `run_codex_eval` duplicates the `"codex"` branch of `run_agent` (`process.py:70-81`) with `write=False, model=None`. Used in `src/awd_builder/evals/runner.py:17,58`, `src/awd_builder/lib.py:56,129`, `tests/core/test_lib.py:12,44`, and mocked in `tests/evals/test_evals.py:573`.
- `src/awd_builder/core/process.py:62-123` — `run_agent` indexes `TOOLS[tool_name]` (raising `KeyError` for keys outside `TOOLS`), branches on `"claude-code"`, `"codex"`, and `"antigravity"`, and falls through to OpenCode CLI (`[exe, "run", ...]`) for any other `tool_name` instead of explicitly matching `"opencode"` and raising on unknown tool names.
- `src/awd_builder/evals/components.py:87-92,101-106` & `src/awd_builder/sync/outputs.py:143-151` — Both duplicate checking `f"{kind}/{source.stem}"` and `f"{kind}/{name}"` against route exclusions.
- `src/awd_builder/lib.py`, `app.py`, `overrides.py`, `switch.py`, `enhance.py` & `src/awd_builder/sync/__init__.py:16,20,22,35,97-99` — Top-level re-export shims are still imported by `sync/__init__.py:35` (`from ..app import ...`) and 9 test files; `sync/__init__.py` re-exports `_load_manifest`, `_component_name`, `_markdown_parts`.

## Root Cause Hypothesis

Following the v0.5.x package split (`cli/`, `core/`, `plan/`, `scaffold/`, `sync/`, `evals/`), backward-compatibility shims, transitional aliases, and pre-refactor signatures were kept to avoid breaking internal/test callers, leaving dead parameters, duplicate helpers, and stale docstrings behind. Confidence: high.

## Proposed Remediation

**Preferred**: Execute B1–B7 incrementally while keeping `python -m unittest discover -s tests` and `ruff check` green after each change:

1. **B1**: Update `src/awd_builder/__init__.py` docstring to list all supported harnesses (or reference `WORKFLOW_HARNESS_NAMES` / `HARNESS_NAMES`). Note: if kept static in docstring (since Python module docstrings are literals), ensure it matches `core/constants.py`.
2. **B2**: Remove `EXTERNAL_SKILLS` from `scaffold/workflow.py` and `scaffold/__init__.py`; replace `AGENT_FORMAT_HINTS` dict with a string constant (e.g., `CANONICAL_AGENT_FORMAT_HINT`); remove `tool` from `item_path(kind, name)` and `tool_name` from `build_prompt(kind, item, agent_model=None, *, scripts=None, gates=None)`; update callers in `scaffold/reconcile.py`, `scaffold/workflow.py`, `tests/scaffold/test_scaffold_memory.py:107`, and `tests/scaffold/test_scripts_gates.py`.
3. **B3**: Replace all `is_eval_route_excluded` calls with `is_route_excluded` in `evals/components.py` and `evals/runner.py`; remove `is_eval_route_excluded` from `plan/exclusions.py` and `lib.py`.
4. **B4 & B5**: In `core/process.py`, handle `tool_name == "opencode"` explicitly and raise `WorkflowError` (or `ValueError`—check caller expectations) for unknown `tool_name` values (including keys missing from `TOOLS` instead of raw `KeyError`). Remove `run_codex_eval` from `core/process.py` and `lib.py`; update `evals/runner.py` to call `run_agent("codex", prompt, target, write=False, timeout=timeout, model=None)`; update `tests/core/test_lib.py` and `tests/evals/test_evals.py:573`.
5. **B6**: Add `component_routes(kind, path)` (e.g., in `plan/exclusions.py` or `sync/outputs.py` / `core/`) returning the candidate routes (`f"{kind}/{path.stem}"` and `f"{kind}/{name}"` from frontmatter) and use it in both `evals/components.py` and `sync/outputs.py`.
6. **B7**: Expose `markdown_parts`, `component_name`, `load_manifest` publicly in `sync/__init__.py`. Decide whether to remove the 5 top-level shims (`lib.py`, `app.py`, `overrides.py`, `switch.py`, `enhance.py`); if removing, update `sync/__init__.py:35` and all 9 test files to import from the subpackages directly.

**Alternatives**:
- Keep `lib.py` (or all top-level shims) as a documented public facade if external scripts import `awd_builder.lib`, while still cleaning up `sync/__init__.py:35` and internal/test imports.

**Files likely to change**:
- `src/awd_builder/__init__.py`
- `src/awd_builder/core/process.py`
- `src/awd_builder/plan/exclusions.py`
- `src/awd_builder/evals/components.py`
- `src/awd_builder/evals/runner.py`
- `src/awd_builder/scaffold/__init__.py`
- `src/awd_builder/scaffold/prompts.py`
- `src/awd_builder/scaffold/workflow.py`
- `src/awd_builder/scaffold/reconcile.py`
- `src/awd_builder/sync/__init__.py`
- `src/awd_builder/sync/outputs.py`
- `src/awd_builder/{lib,app,overrides,switch,enhance}.py` (if B7 removes shims)
- `tests/core/test_lib.py`, `tests/evals/test_evals.py`, `tests/scaffold/test_scaffold_memory.py`, and other test files importing shims

**Tests to add or update**:
- Verify `run_agent("codex", ..., write=False, model=None)` produces the exact same command args as the removed `run_codex_eval`.
- Add test confirming `run_agent("unknown-tool", ...)` raises rather than falling through to OpenCode.
- Update `tests/evals/test_evals.py:573` mock target from `run_codex_eval` to `run_agent`.
- Add/update unit tests for `component_routes(kind, path)`.

## Risks & Considerations

- Removing `lib.py` / `app.py` / `EXTERNAL_SKILLS` / `AGENT_FORMAT_HINTS` / `is_eval_route_excluded` / `run_codex_eval` breaks any external consumer importing those backward-compatibility symbols.
- Removing `tool_name` from `build_prompt` breaks positional 3-arg calls (such as `tests/scaffold/test_scaffold_memory.py:107`).
- `run_agent` currently raises `KeyError` when `tool_name not in TOOLS`; changing it to `WorkflowError` or `ValueError` should be checked against `cli/main.py` error handling and existing tests.

## Open Questions

- [NEEDS CLARIFICATION: For B7, should the top-level shims (`lib.py`, `app.py`, `overrides.py`, `switch.py`, `enhance.py`) be removed completely, or kept as deprecated shims while migrating internal/test imports?]
- [NEEDS CLARIFICATION: For B5, should `run_agent` raise `WorkflowError` or `ValueError` on unknown tool names?]
