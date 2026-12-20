# Research: Phase D

## R1. Plan kind detection (D3)
- **Decision**: Detect from content: workflow plans carry workflow keys (e.g. `agents`/`skills`/`commands`/`harnesses`), app plans carry the app-plan keys defined by `app-workflow-plan.template.yaml`. File-name matching is only a fallback hint for empty or ambiguous files.
- **Rationale**: The file-name check is duplicated in `cli/commands/sync.py`, `cli/commands/switch.py` and `sync/__init__.py`; custom `--plan` names misclassify.
- **Alternatives**: explicit `kind:` field (adds a plan format change, rejected for now; may be accepted optionally); keep name check (rejected).

## R2. generator_model (D4)
- **Decision**: Normalize into `Plan.generator_model`. Accept `model` (legacy) or `generator_model`; if both are present and differ, raise `WorkflowError`. Writers keep emitting what templates already use; templates are not changed in this feature.
- **Rationale**: Eval reports already emit `generator_model`. A purely additive read path breaks nothing.
- **Alternatives**: hard rename (breaking per Constitution III); deprecation warning on `model` (deferred, optional).

## R3. Component model (D1)
- **Decision**: Frozen `@dataclass` `Component(kind, name, source, routes, frontmatter)` plus `load_canonical_components(target)` built on `sync/markdown.py` (`markdown_parts`, `component_name`, `component_routes`).
- **Rationale**: Python 3.9-compatible; no new dependency; reuses existing helpers.
- **Alternatives**: `TypedDict` (no behavior), pydantic (new dependency, rejected by Constitution V).

## R4. Error dispatch (D5)
- **Decision**: Commands let `WorkflowError` propagate; `cli/main.py` catches it once, prints the message to stderr and returns exit code 2. Other exceptions are not caught.
- **Rationale**: Matches Constitution III. Currently ~7 try/except blocks in `cli/commands/{app,blueprint,scaffold}.py` plus others.
- **Alternatives**: decorator per command (still repeated); exception subclasses with exit codes (YAGNI).
- **Risk**: Some handlers do cleanup or custom messages. Audit each before removal and keep only those that add behavior.

## R5. Reporter (D6)
- **Decision**: `core/report.py` offers `info`, `warn`, `step`, with an injectable/quiet instance. `evals/runner.py` passes a quiet reporter instead of `redirect_stdout`. `core/terminal.py` (`print_step`) is wrapped by or folded into it.
- **Rationale**: Removes the global-state hack. Default text output is unchanged.
- **Alternatives**: `logging` (changes the output format; rejected).

## R6. Harness descriptors (D2)
- **Decision**: Frozen `HarnessSpec(name, aliases, uses_agents_dir, hint, speckit_key, capabilities...)` in `core/harnesses.py`. `AGENTS_DIR_HARNESSES`, `HARNESS_ALIASES`, `HARNESS_HINTS` and the Spec Kit mapping become derived values, so existing importers keep working. `sync/outputs.py` reads specs; per-harness writer functions are registered by name, with a fallback to the existing branch for unmigrated harnesses.
- **Rationale**: Satisfies "data-driven" in Constitution IV and allows incremental migration.
- **Alternatives**: class-per-harness adapter hierarchy (more code than the data requires; may be adopted for output writers only if the tables prove insufficient).
- **Verified (T002)**: `TOOLS["codex"]` and `TOOLS["antigravity"]` intentionally use `.agents/skills` (same path as `LEGACY_CANONICAL_SKILLS`) because both harnesses are in `AGENTS_DIR_HARNESSES` and read runtime skills from `.agents/skills` (used by `evals/workflows.py` for `eval-creator` and `scaffold/workflow.py` for external skills). `agents_dir`/`commands_dir` on `TOOLS` are only used by `scaffold/workflow.py` for directory setup/display and can remain unchanged.

## R7. Test strategy
- Golden/parity: run sync before and after on fixtures and compare bytes; the existing `tests/sync/test_golden_outputs.py` covers this.
- New tests: loader parity, plan normalization (kind by content, renamed file, conflicting model keys, legacy tool/integration), error dispatch exit code and stderr, quiet reporter, harness-table derivation.
