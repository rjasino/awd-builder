# Implementation Plan: Routing Evaluation Process Improvements

**Branch**: `009-routing-eval-improvements` | **Date**: 2027-01-02 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/009-routing-eval-improvements/spec.md`

## Summary

Upgrade `awd-builder evals` from single-run, single-file routing checks into a durable, multi-harness evaluation workflow:
1. **Per-harness result storage & comparison matrix**: default outputs move to `evals/results/<harness>.{json,md}` (plus `.holdout`/`.fresh`/`.outcomes` variants) so independent per-harness runs never overwrite each other; add `--all-harnesses` / repeatable `--harness` on `evals run`, `--harness` on `evals diagnose`, and a new `evals compare` subcommand rendering a route × harness × model matrix with staleness detection.
2. **Multi-trial execution & risk-based pass-rate gates**: add `--trials`, `--threshold` (default 90%), and `--critical-threshold` (default 100%) with per-trial records, aggregated pass rates, critical-case blocking, and rule-of-three confidence notes.
3. **Frozen case contract & safe generation**: extend routing case schema with optional backward-compatible `route`, `type`, `critical`, `expect`/`expected`, `must_not`, and `status`; keep `evals init` non-destructive when approved cases exist.
4. **Separate eval sets (`frozen`, `holdout`, `fresh`)**: enforce gates on `frozen`/`holdout`, protect `holdout` from generation and failure-analysis prompts, run `fresh` non-blocking, and add `evals promote` to move reviewed cases from `fresh` to `frozen`.
5. **Trace-based route detection adapters**: add a data-driven per-harness trace extractor preferring observed tool/skill/command calls over self-reported prose, recording `detection_source` and flagging mismatches.

## Technical Context

**Language/Version**: Python `>=3.12` (declared in `pyproject.toml`)

**Primary Dependencies**: `PyYAML>=6.0` only (standard library for JSON, hashing, statistics notes, `pathlib`, `argparse`, `unittest`)

**Storage**: Project-local YAML (`evals/routing.yaml`, `evals/holdout.yaml`, `evals/fresh.yaml`) and JSON/Markdown reports (`evals/results/*.json`, `evals/results/*.md`)

**Testing**: `unittest` (hermetic tests with `tempfile` and `unittest.mock.patch`; runnable via `python -m unittest discover -s tests`)

**Target Platform**: Windows, macOS, Linux (CLI via `pipx`/`uv tool`)

**Project Type**: CLI tool (`awd-builder`)

**Performance Goals**: `evals compare` aggregates saved per-harness JSONs locally in `< 1s` without invoking any agent CLI; multi-trial overhead scales linearly with `--trials`

**Constraints**: Zero new runtime dependencies; backward-compatible with legacy `evals/routing.yaml` and `evals/results.json` (`version: 1`); no raw tracebacks for expected failures (`WorkflowError`)

**Scale/Scope**: Typical workflows have 3–5 harnesses, 10–60 routing cases, 1–5 trials per case

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Pre-Design | Post-Design | Notes |
|-----------|------------|-------------|-------|
| I. Pythonic, Typed, Readable Code | PASS | PASS | New modules (`traces.py`, `compare.py`) and modified functions carry type hints, docstrings, `pathlib.Path`, narrow exception handling, and `encoding="utf-8"`. |
| II. Test-First Quality | PASS | PASS | All new CLI flags, schema rules, trace adapters, multi-trial gates, promote flow, and comparison matrix covered by hermetic `unittest` tests. |
| III. Predictable CLI Contract | PASS | PASS | Additive flags only; legacy `evals/routing.yaml` and `evals/results.json` remain valid; exit codes follow contract (`0` on `fresh` findings, `1` on gate failures, `WorkflowError` on invalid input). |
| IV. Maintainable Module Design | PASS | PASS | Changes stay strictly inside `cli/commands/evals.py`, `core/constants.py`, and focused `evals/` modules; trace extraction uses a data-driven adapter registry dict. |
| V. Minimal Dependencies & Portability | PASS | PASS | Zero new dependencies; `yaml.safe_load` only; `pathlib` everywhere; explicit UTF-8 encoding. |

## Project Structure

### Documentation (this feature)

```text
specs/009-routing-eval-improvements/
├── spec.md              # Feature specification
├── checklists/
│   └── requirements.md  # Spec quality checklist
├── plan.md              # This file
├── research.md          # Phase 0 design decisions
├── data-model.md        # Phase 1 entities & schemas
├── quickstart.md        # Phase 1 validation guide
└── contracts/
    └── cli-contract.md  # CLI contract for evals commands
```

### Source Code (affected files)

```text
src/awd_builder/
├── core/
│   └── constants.py         # Eval set names, default paths, case types, default thresholds
├── cli/
│   └── commands/
│       └── evals.py         # Repeatable --harness, --all-harnesses, --set, --trials, --threshold,
│                            # --critical-threshold, --append, evals compare, evals promote
└── evals/
    ├── __init__.py          # Export compare, promote alongside init, run, diagnose
    ├── cases.py             # Enriched case schema (route, type, critical, expect/expected, must_not, status)
    ├── traces.py            # NEW: data-driven per-harness trace route extraction adapters
    ├── runner.py            # Multi-trial execution, trace-first scoring, must_not / none validation
    ├── report.py            # Per-harness default paths, v2 multi-trial payload, pass-rate & confidence summary
    ├── compare.py           # NEW: aggregate saved per-harness runs into route × harness × model matrix
    └── workflows.py         # Non-destructive init, multi-harness run, set routing, holdout protection, promote

tests/
└── evals/
    ├── test_evals.py        # Existing tests + multi-trial, per-harness paths, safe init, set gating
    ├── test_traces.py       # NEW: simulated harness traces, mismatch flagging, self-report fallback
    └── test_compare.py      # NEW: comparison matrix, staleness detection, legacy results.json compatibility
```

**Structure Decision**: Extends the existing `src/awd_builder/evals/` subpackage with two small, single-responsibility modules (`traces.py` and `compare.py`) rather than bloating `runner.py` or `report.py`.

## Complexity Tracking

No constitution violations; no extra runtime dependencies or cross-package architectural changes required.
