# Phase 0 Research: Separate SOP Blueprint from Workflow Plan

## Confirmed Design Decisions (from Spec Clarifications)

1. **`workflow-plan.yaml` `sop:` omission (`Q1: A`)**
   - **Decision**: `workflow-plan.yaml` omits the `sop:` section completely and keeps only lightweight provenance: top-level `blueprint: blueprint.yaml` (optional relative path) and `sop_steps: [<step-id>, ...]` on `agents`, `skills`, `commands`, `scripts`, and `gates`.
   - **Rationale**: Prevents duplicating SOP content across two files and enforces a single source of truth (`sop:` lives exclusively in `blueprint.yaml`).
   - **Alternatives considered**: Keeping a read-only `sop:` summary in `workflow-plan.yaml` (rejected due to drift/duplication) or omitting provenance altogether (rejected because traceability from components to SOP steps is valuable for reviews and evals).

2. **`scaffold init` without `blueprint.yaml` (`Q2: A`)**
   - **Decision**: When `blueprint.yaml` is absent (and `--from-blueprint` is not passed), `awd-builder scaffold init` preserves the existing `--template` starter behavior (`general`, `operations`, `research`, `software`) and writes a starter `workflow-plan.yaml`.
   - **Rationale**: Preserves backwards compatibility for manual/template-driven workflows that do not start from an SOP or interview.
   - **Alternatives considered**: Requiring `blueprint.yaml` everywhere (rejected as breaking for template-only users).

3. **Interactive non-SOP `scaffold interview` (`Q3: A`)**
   - **Decision**: When running `awd-builder scaffold interview` interactively without `--sop-file`, it also writes `blueprint.yaml` first so `awd-builder scaffold init` uniformly generates `workflow-plan.yaml`.
   - **Rationale**: Keeps a single, predictable 3-step pipeline (`scaffold interview` → `scaffold init` → `scaffold run`) regardless of whether the user starts from SOP files or Q&A prompts.
   - **Alternatives considered**: Writing `workflow-plan.yaml` directly for non-SOP interviews (rejected because it creates two divergent `interview` output contracts).

## Codebase Integration Findings

4. **Plan Resolution & Loader Split (`src/awd_builder/plan/loader.py`)**
   - **Decision**: `resolve_plan_file(target, plan_arg=None)` will resolve `target / PLAN_FILE` (`workflow-plan.yaml`) by default instead of preferring `blueprint.yaml`. Add `resolve_blueprint_file(target, plan_arg=None)` (defaulting to `target / BLUEPRINT_FILE`) and `load_blueprint(path)` calling `validate_blueprint()`.
   - **Rationale**: `scaffold run`, `sync`, `switch`, and `evals` all call `resolve_plan_file()` / `load_plan()`; changing the default there immediately aligns all downstream commands with `workflow-plan.yaml`.

5. **Validation Split (`src/awd_builder/plan/validation.py`)**
   - **Decision**: Introduce `validate_blueprint(blueprint)` which requires `name`, `harnesses`, `generator`, and a valid `sop` mapping, and **forbids** top-level `agents`, `skills`, `commands`, `scripts`, `gates`, as well as `mapping` inside `sop.steps[]`. Keep `validate_plan(plan)` for `workflow-plan.yaml` (validating `agents`, `skills`, `commands`, `scripts`, `gates`, optional `blueprint` provenance, and `sop_steps` references).
   - **Rationale**: Clear schema boundaries prevent component leakage into `blueprint.yaml` and ensure `workflow-plan.yaml` is validated for runnable components.

6. **Read-Only Layer 1 SOP Enforcement (`src/awd_builder/scaffold/sop_ingest.py` & `interview.py`)**
   - **Decision**: Stop calling `persist_clarifications()` to write back into Layer 1 SOP files (deprecate/disable writeback in `sop_ingest.py`). Store answered `open_questions` in `blueprint.yaml` under `sop.clarifications` as `{question, answer}` entries.
   - **Rationale**: Domain-expert SOP documents (Markdown, PDF, DOCX, images) must never be mutated by tooling.

7. **Backwards Compatibility for `--blueprint` Flag**
   - **Decision**: Retain `--blueprint` on `awd-builder scaffold interview` as a deprecated no-op (emitting a deprecation warning if passed) since `interview` now always writes `blueprint.yaml`.
   - **Rationale**: Avoids breaking existing scripts/invocations while eliminating the two-mode confusion.
