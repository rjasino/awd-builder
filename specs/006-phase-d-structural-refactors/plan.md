# Implementation Plan: Phase D Structural Refactors

**Branch**: `006-phase-d-structural-refactors` | **Date**: 2026-12-20 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/006-phase-d-structural-refactors/spec.md`

## Summary

Behavior-preserving refactor of `src/awd_builder/` in six steps: central error dispatch (D5), a reporter (D6), a typed `Component` and shared loader (D1), a normalized `Plan` (D3), `generator_model` with backward-compatible `model` (D4), and data-driven harness descriptors (D2). D7 is excluded. Generated outputs, CLI flags and plan file formats stay unchanged. The golden tests guard this.

## Technical Context

**Language/Version**: Python >=3.9 (per `pyproject.toml`); `from __future__ import annotations` in new modules

**Primary Dependencies**: PyYAML only (no new runtime dependencies)

**Storage**: Files (plan YAML, canonical markdown, manifest JSON); no schema change

**Testing**: `unittest` (also runnable by pytest) under `tests/{cli,core,evals,plan,scaffold,sync}`; `ruff check`

**Target Platform**: Windows, macOS, Linux CLI (`pipx`/`uv tool`)

**Project Type**: single-project CLI

**Performance Goals**: No regression; component loading may be cached per run

**Constraints**: Byte-identical sync output; unchanged stdout text, except warnings/errors, which go to stderr; incremental per-harness migration

**Scale/Scope**: ~7 harnesses, ~60 modules; touches `cli/`, `core/`, `plan/`, `sync/`, `evals/`, `scaffold/`

## Constitution Check

| Principle | Status | Notes |
| --- | --- | --- |
| I. Typed, readable | Pass | Dataclasses with hints and docstrings; `pathlib` only; narrow exceptions |
| II. Test-first | Pass | Each step adds tests first (loader, plan normalization, conflict error, reporter, error dispatch, adapter parity); golden tests unchanged |
| III. Predictable CLI | Pass | Expected failures remain `WorkflowError`, reported by `main` with exit code 2 and message on stderr; no flag, subcommand or plan field is removed (`model` remains supported) |
| IV. Module design | Pass (improves) | Replaces name-based branching with data tables, as the principle requires. `cli/` keeps only dispatch and error reporting; the new reporter lives in `core/` |
| V. Minimal deps | Pass | No new dependencies; Python 3.9-compatible dataclasses |

No violations; Complexity Tracking not needed. Re-check after design: still Pass.

## Project Structure

### Documentation (this feature)

```text
specs/006-phase-d-structural-refactors/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── plan-file.md
└── tasks.md             # created by /speckit-tasks
```

### Source Code (repository root)

```text
src/awd_builder/
├── cli/main.py              # D5: single WorkflowError dispatcher; commands raise
├── cli/commands/*.py        # D5: drop per-command try/except; D3: no file-name plan switch
├── core/report.py           # D6 (new): Reporter info/warn/step, quiet mode
├── core/harnesses.py        # D2: HarnessSpec descriptors and registry; derived legacy tuples
├── core/constants.py        # D2: AGENTS_DIR_HARNESSES, HARNESS_ALIASES, ... derived
├── plan/model.py            # D3/D4 (new): Plan dataclass, normalize_plan
├── plan/loader.py           # D3: load_plan returns Plan; kind from content
├── sync/components.py       # D1 (new): Component, load_canonical_components(target)
├── sync/outputs.py          # D2: data-driven by HarnessSpec
├── evals/components.py      # D1: use shared loader
├── evals/runner.py          # D6: reporter quiet mode replaces redirect_stdout
└── scaffold/*.py            # D6: print -> reporter; D1/D3 consumers

tests/{cli,core,evals,plan,sync}/   # new/updated tests per step
docs/architecture.md                 # E3 update
docs/improvement-opportunities.md    # tick D items
```

**Structure Decision**: Keep the existing subpackage layout; add only `core/report.py`, `plan/model.py` and `sync/components.py`. The shared component loader sits in `sync/`, next to the existing markdown helpers, and `evals/` imports it, as it already does for those helpers.

## Delivery Order

1. D5 (error dispatch), then 2. D6 (reporter), 3. D1 (components), 4. D3 (plan), 5. D4 (generator_model), 6. D2 (harness adapters, one harness per commit). After each: `python -m unittest discover -s tests` and `ruff check`.
