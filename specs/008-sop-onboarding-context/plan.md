# Implementation Plan: SOP Onboarding & Layered Context

**Branch**: `008-sop-onboarding-context` | **Date**: 2026-12-28 | **Spec**: [spec.md](spec.md)  
**Input**: Feature specification from `specs/008-sop-onboarding-context/spec.md`

## Summary

Add SOP-driven onboarding backed by a 3-layer context model: (1) version-controlled canonical `.awd-builder/canonical/onboarding.yaml`, (2) gitignored local structured profile `.awd-builder/memory/profile.json`, and (3) gitignored episodic memory `.awd-builder/memory/memories.json` with optional `category`/`source` fields. Upgrade `/memory export` and `/memory import` to portable v2 bundles (`profile` + `memories`, backward-compatible with v1). Enforce onboarding via a synthetic sync-time `require-onboarding` gate on agents/commands when `sop.onboarding.required: true` (exempting `/onboard` and `/memory`), while keeping all onboarding files installed without a blocking gate when `required: false`. Install only on SOP workflows.

## Technical Context

**Language/Version**: Python `>=3.12` (`pyproject.toml`)  
**Primary Dependencies**: `PyYAML>=6.0` (no new runtime dependencies)  
**Storage**: YAML (`.awd-builder/canonical/onboarding.yaml`) and UTF-8 JSON (`.awd-builder/memory/profile.json`, `.awd-builder/memory/memories.json`)  
**Testing**: Standard library `unittest` (hermetic temp directories, no network/CLI dependencies)  
**Linting**: `ruff check .` (target `py312`, line-length `120`)  
**Target Platform**: Windows, macOS, Linux  
**Project Type**: CLI tool (`awd-builder`)  
**Constraints**: Pure `pathlib.Path`, `yaml.safe_load`, no secrets stored in profile/memories, existing `/.awd-builder/memory/` `.gitignore` rule covers `profile.json`, all bundled assets registered in `pyproject.toml`.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | Notes |
| --- | --- | --- |
| I. Pythonic, Typed, Readable Code | PASS | Type hints, docstrings, `pathlib.Path`, explicit UTF-8, narrow exceptions (`WorkflowError`). |
| II. Test-First Quality | PASS | Hermetic `unittest` coverage in `tests/scaffold/test_onboarding.py` and `tests/test_package_data.py`. |
| III. Predictable CLI Contract | PASS | No breaking CLI changes; idempotent install (`onboarding.yaml` updates only on strictly higher `schema_version`, `profile.json` never overwritten). |
| IV. Maintainable Module Design | PASS | Clean subpackage boundaries (`core/`, `plan/`, `sync/`, `scaffold/`, `resources/`); bundled assets added to `pyproject.toml`. |
| V. Minimal Dependencies & Portability | PASS | Zero new dependencies; `yaml.safe_load` only; UTF-8 JSON/YAML. |

Post-design re-check: **PASS** (no violations, no complexity exceptions needed).

## Project Structure

### Documentation (this feature)
```text
specs/008-sop-onboarding-context/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── onboarding-and-memory.md
├── checklists/
│   └── requirements.md
└── spec.md
```

### Source Code (repository root)
```text
pyproject.toml                                                # register resources/skills/workflow-onboarding/*.md
src/awd_builder/
├── core/constants.py                                         # PROFILE_FILE, ONBOARDING_* constants
├── plan/validation.py                                        # check_sop_onboarding() called by check_sop()
├── resources/
│   ├── commands/memory.md                                    # v2 export/import docs
│   ├── commands/onboard.md                                   # NEW: /onboard command
│   ├── skills/workflow-memory/SKILL.md                       # 3-layer context + optional fields + v2 bundle
│   └── skills/workflow-onboarding/SKILL.md                   # NEW: start/status/update/reset protocol
├── scaffold/
│   ├── interview_prompt.py                                   # add sop.onboarding to interview prompt
│   ├── onboarding.py                                         # NEW: build_onboarding_schema(), install_onboarding_files()
│   ├── prompts.py                                            # add sop.onboarding to SOP/blueprint prompts + MEMORY_AGENT_POLICY
│   └── workflow.py                                           # reserve onboarding names + wire _resolve_sop_for_onboarding()
└── sync/
    ├── gates.py                                              # load_onboarding_gate(), ONBOARDING_EXEMPT_ROUTES, render instruction
    └── outputs.py                                            # include onboarding gate in build_outputs()
tests/
├── scaffold/test_onboarding.py                               # NEW: validation, prompts, install, version bump, gate tests
└── test_package_data.py                                      # verify workflow-onboarding skill & onboard command assets
README.md                                                     # document 3-layer model, /onboard, v2 export/import
docs/architecture.md                                          # document onboarding module, assets, and synthetic gate
```

## Key Implementation Details

1. **SOP resolution**: `scaffold/workflow.py:_resolve_sop_for_onboarding(plan, target)` checks inline `plan["sop"]` first, then loads the referenced `plan["blueprint"]` file via `load_blueprint()`. Non-SOP workflows return `None` and skip `install_onboarding_files()`.
2. **Non-destructive schema evolution**: `install_onboarding_files()` writes `.awd-builder/canonical/onboarding.yaml` only when missing or when `new_schema_version > existing_schema_version`. It never overwrites an existing `.awd-builder/memory/profile.json`.
3. **Sync-time gate**: `sync/gates.py:load_onboarding_gate(target)` returns `None` when `onboarding.yaml` is missing or has `required: false`. Otherwise it emits a synthetic `require-onboarding` gate applied to `agent/*` and `command/*`, exempting `command/onboard` and `command/memory`. `gate_enforcement_warnings()` skips `kind == "onboarding"`.
4. **Reserved names**: `("skill", "workflow-onboarding")` and `("command", "onboard")` are reserved in `scaffold/workflow.py`.
5. **Backward compatibility**: `memories.json` stays `version: 1` with optional `category`/`source` fields; `/memory import` accepts both v1 (`memories` only) and v2 (`profile` + `memories`) bundles.

## Complexity Tracking

No constitution violations or extra runtime dependencies.
