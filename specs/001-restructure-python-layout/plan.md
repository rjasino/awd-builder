# Implementation Plan: Restructure Codebase to Standard Python Layout

**Branch**: `001-restructure-python-layout` | **Date**: 2026-12-02 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/001-restructure-python-layout/spec.md`

## Summary

Split the flat `src/awd_builder/*.py` modules (largest: `evals.py` ~1100 lines, `sync.py` ~760, `lib.py` ~540 mixing constants, plan validation, state, and subprocess helpers) into cohesive subpackages (`cli`, `core`, `plan`, `sync`, `evals`, `scaffold`, `resources`) with no behavior change. Approach: a strictly mechanical, move-only refactor done one package at a time, with the full test suite green after every step, thin compatibility shims at the old module paths, a mirrored `tests/` tree, and a new `docs/architecture.md`. See [research.md](research.md) for decisions.

## Technical Context

**Language/Version**: Python >=3.9 (per `pyproject.toml` and constitution)

**Primary Dependencies**: PyYAML>=6.0 (unchanged; no new runtime deps)

**Storage**: Files only (plans, canonical agent/skill/command markdown, `.awd-builder/state.json`, sync manifest)

**Testing**: `unittest` (also runs under pytest); hermetic, uses `unittest.mock.patch` heavily on module attributes (e.g. `awd_builder.lib._run`, `awd_builder.evals.run_agent`)

**Target Platform**: Windows, macOS, Linux; installed via pipx/uv tool

**Project Type**: single project, CLI (`awd-builder`, `python -m awd_builder`)

**Performance Goals**: No regression in CLI startup; no new heavy imports

**Constraints**: Zero behavior change; byte-identical generated output; entry point `awd_builder.cli:main` preserved; package-data assets still shipped

**Scale/Scope**: ~3,400 LOC source in 11 modules, ~2,450 LOC tests in 9 files

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | Notes |
|---|---|---|
| I. Pythonic, typed, readable | PASS | Move-only; docstrings preserved. Type hints added where public names are touched. |
| II. Test-first quality | PASS | Existing suite is the safety net; a golden-output test and a package-data load test are added *before* moving code. No test deleted/weakened; only patch targets/imports updated. |
| III. Predictable CLI contract | PASS | Commands, flags, exit codes, output unchanged; `awd_builder.cli:main` kept. |
| IV. Maintainable module design | **NEEDS AMENDMENT** | Principle names concrete files (`cli.py`, `lib.py`, `sync.py` ...). The new layout supersedes those names, so the constitution must be amended in the same PR (see Complexity Tracking). Its intent (thin CLI, data-driven harnesses, no third-time duplication, assets in package-data) is upheld. |
| V. Minimal deps & portability | PASS | No dependency change. |
| Layout standard (`src/awd_builder/`, `__version__`, `cli:main`) | PASS | Preserved. |
| Workflow gates | PASS with action | Bump `__version__` (MINOR; shims keep imports working); update `README`/`docs`. NOTE: `docs` is listed in `.gitignore`, so it must be un-ignored for `docs/architecture.md` (referenced by the constitution) to be committed. |

**Post-design re-check (after Phase 1)**: unchanged. The only required actions are the Principle IV amendment and the `.gitignore` `docs` fix.

## Project Structure

### Documentation (this feature)

```text
specs/001-restructure-python-layout/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── public-interface.md
└── tasks.md             # created by /speckit-tasks
```

### Source Code (repository root)

```text
src/awd_builder/
├── __init__.py              # __version__ only
├── __main__.py
├── cli/
│   ├── __init__.py          # re-exports main (keeps awd_builder.cli:main)
│   ├── main.py              # build_parser(), main(), WorkflowError reporting
│   └── commands/            # register()/run() per subcommand; thin, call domain packages
│       ├── init.py  sync.py  switch.py  enhance.py
│       ├── evals.py  overrides.py  app.py
├── core/
│   ├── errors.py            # WorkflowError
│   ├── constants.py         # file names, canonical dirs, harness tables, TOOLS
│   ├── harnesses.py         # normalize_harness_name, resolve_active_*
│   ├── fs.py                # load_yaml, write_template, ensure_gitignore_rules
│   ├── state.py             # load_state, save_state
│   └── process.py           # find_executable, run_checked, run_agent, run_codex_eval, _run
├── plan/
│   ├── loader.py            # load_plan
│   ├── validation.py        # validate_plan, check_*
│   └── exclusions.py        # workflow_*_exclusions, is_*_excluded, components, workflow_*
├── sync/
│   ├── markdown.py          # _markdown_parts, _yaml_frontmatter, _toml_*
│   ├── overrides.py         # agent override validation/merge
│   ├── outputs.py           # _agent_output, _command_output, _skill_outputs, build_outputs
│   ├── manifest.py          # _digest, _load_manifest, _manifest_outputs, adopt_existing_files
│   └── engine.py            # ensure_canonical_layout, sync_workflow
├── evals/
│   ├── components.py        # load_canonical_components, catalogs, snapshot/drift
│   ├── cases.py             # load_cases, parse_route, route aliases
│   ├── runner.py            # run_eval_harness, _execute_routing_cases, workspace
│   ├── analysis.py          # prompts, analyze_in_isolation
│   └── report.py            # save_results, save_summary, markdown helpers
├── scaffold/
│   ├── prompts.py           # AGENT_FORMAT_HINTS, build_prompt, item_path
│   ├── workflow.py          # scaffold(), ensure_gitignore, copy_missing_files
│   ├── memory.py            # install_memory_files, MEMORY_AGENT_POLICY
│   └── app.py               # app plan load/validate, speckit setup
└── resources/
    ├── templates/  skills/  commands/

tests/
├── cli/  core/  plan/  sync/  evals/  scaffold/   # mirror package
├── fixtures/
└── test_package_data.py, test_golden_outputs.py   # new safety-net tests
docs/architecture.md
```

**Structure Decision**: Single-project `src/` layout, one subpackage per responsibility. `switch` and `enhance` logic is small and folds into `cli/commands` plus `sync`. Final module boundaries are verified during implementation against actual function dependencies; names may shift without changing requirements. Old module paths (`awd_builder.lib`, `.sync`, `.evals`, `.scaffold`, `.app`, `.overrides`, `.switch`, `.enhance`) become thin re-export shims for one release.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| Amend constitution Principle IV (file names `cli.py`, `lib.py`, `sync.py` ...) | The refactor is the feature; those files no longer exist | Keeping the old names would block the restructure goal; amend to describe packages by responsibility (PATCH/MINOR bump) |
| Compatibility shims at old module paths | FR-009; avoid breaking importers | Hard removal is a breaking change (MAJOR) with no present benefit; shims are one-line re-exports, removed next MAJOR |
| Subpackage count (7) | One per responsibility to meet the ~400-line goal | Fewer packages would leave `evals`/`sync` oversized or `core` a dumping ground |
