# Implementation Plan: Configurable Script Runtime Defaulting to Shell

**Branch**: `005-script-runtime-option` | **Date**: 2026-12-19 | **Spec**: [spec.md](file:///C:/Projects/awd-builder/specs/005-script-runtime-option/spec.md)

**Input**: Feature specification from `/specs/005-script-runtime-option/spec.md`

## Summary

Change the default script runtime from `python` to `shell` across plan validation, scaffolding, reconciliation, prompts, and harness sync, while allowing users to choose `python`, `node`, or `shell` in `workflow-plan.yaml` at both the plan level (`script_runtime`) and per-script level (`scripts[].runtime`). Centralize `DEFAULT_SCRIPT_RUNTIME = "shell"` and a single runtime-resolution helper in `core/`/`plan/` so all subpackages stay consistent.

## Technical Context

**Language/Version**: Python >=3.9 (as declared in `pyproject.toml`)  
**Primary Dependencies**: `PyYAML` only (no new dependencies)  
**Storage**: Local filesystem YAML/Markdown/script files (`workflow-plan.yaml`, `.awd-builder/canonical/scripts/<name>/spec.yaml`, `.awd-builder/canonical/scripts/<name>/run.{sh,py,js}`)  
**Testing**: `unittest` (`python -m unittest discover -s tests -p "test_*.py"`)  
**Target Platform**: Cross-platform CLI (Windows, macOS, Linux)  
**Project Type**: CLI / Python package (`src/awd_builder/`)  
**Performance Goals**: Negligible overhead (in-memory dict lookup and YAML validation)  
**Constraints**: Must remain backward-compatible with existing `workflow-plan.yaml` and `spec.yaml` files that explicitly specify `runtime: python` or `runtime: node`; must not break Python 3.9 compatibility or add runtime dependencies.  
**Scale/Scope**: Touches `core/`, `plan/`, `scaffold/`, `sync/`, `README.md`/docs/prompts, and `tests/`.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- **I. Pythonic, Typed, Readable Code**: PASS — New constants and helper functions will use `from __future__ import annotations`, type hints, PEP 257 docstrings, and `pathlib.Path`.
- **II. Test-First Quality (NON-NEGOTIABLE)**: PASS — All new validation, scaffolding, reconciliation, prompt, and sync behaviors will be covered by hermetic `unittest` tests using `tempfile` directories.
- **III. Predictable CLI Contract**: PASS — Invalid `script_runtime` or `scripts[].runtime` values raise `WorkflowError` with actionable messages; existing explicit `python`/`node` plans remain valid.
- **IV. Maintainable Module Design**: PASS — Centralizing `DEFAULT_SCRIPT_RUNTIME` and `resolve_script_runtime()` in `core/` eliminates duplicated `"python"` fallbacks across `plan/`, `scaffold/`, and `sync/`.
- **V. Minimal Dependencies & Portability**: PASS — Uses only standard library + `PyYAML`; no OS-specific path or shell assumptions in Python code.

*Post-Phase 1 Re-check*: PASS — `data-model.md` and `contracts/workflow-plan-script-runtime.md` introduce no new dependencies, no breaking changes to explicit runtimes, and a clean single-source-of-truth resolution rule.

## Project Structure

### Documentation (this feature)

```text
specs/005-script-runtime-option/
├── plan.md              # This file (/speckit-plan command output)
├── research.md          # Phase 0 output (/speckit-plan command)
├── data-model.md        # Phase 1 output (/speckit-plan command)
├── quickstart.md        # Phase 1 output (/speckit-plan command)
├── contracts/           # Phase 1 output (/speckit-plan command)
│   └── workflow-plan-script-runtime.md
└── tasks.md             # Phase 2 output (/speckit-tasks command - NOT created by /speckit-plan)
```

### Source Code (repository root)

```text
src/awd_builder/
├── core/
│   └── constants.py     # DEFAULT_SCRIPT_RUNTIME = "shell", SCRIPT_RUNTIMES, runtime/entrypoint helpers
├── plan/
│   └── validation.py    # Validate top-level script_runtime and per-script runtime
├── scaffold/
│   ├── scripts.py       # Default entrypoint/starter generation using resolved runtime
│   ├── reconcile.py     # Reconcile/migrate script runtime & entrypoint using plan + script
│   └── prompts.py       # Update workflow-plan prompt template & script/wiring prompts
└── sync/
    └── gates.py         # Default _script_command() fallback to DEFAULT_SCRIPT_RUNTIME ("shell")

tests/
├── plan/
│   └── test_sop_validation.py
└── scaffold/
    ├── test_scripts_gates.py
    └── test_enhance_unified.py
```

**Structure Decision**: Reuse the existing `src/awd_builder/` subpackage layout (`core/`, `plan/`, `scaffold/`, `sync/`) and matching `tests/` modules without introducing new subpackages.

## Complexity Tracking

No Constitution Check violations. No extra complexity tracking entries required.
