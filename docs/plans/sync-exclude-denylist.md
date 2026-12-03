# Plan: Formal `sync.exclude` Denylist in `workflow-plan.yaml`

## Summary

Add a `sync.exclude` setting to `workflow-plan.yaml` to formally configure a denylist of canonical components (`agent/<pattern>`, `skill/<pattern>`, `command/<pattern>`) to skip during `awd-builder sync` and other commands that invoke sync (`scaffold`, `enhance`, `switch`). The setting will reuse the same route syntax and `*` / `?` wildcard (`fnmatchcase`) matching semantics already established by `evals.exclude`.

- **Current Version**: `0.2.0` ([`src/awd_builder/__init__.py`](file:///C:/Projects/awd-builder/src/awd_builder/__init__.py))
- **Suggested Version**: `0.2.1` (Patch version bump)
  - **Rationale**: Incremental patch release (`0.2.0` → `0.2.1`) before the next minor feature milestone. Existing `workflow-plan.yaml` files without `sync` continue to work without changes.

---

## Analysis

### 1. Existing Exclusion Pattern (`evals.exclude`)
In [`src/awd_builder/lib.py`](file:///C:/Projects/awd-builder/src/awd_builder/lib.py), route exclusions are already implemented for evals:
- `EVAL_ROUTE_PATTERN` (`^(agent|skill|command)/(?:[a-z0-9*?]+(?:-[a-z0-9*?]+)*)$`) validates route patterns using `agent/<pattern>`, `skill/<pattern>`, or `command/<pattern>` with lowercase kebab-case and `*` / `?` wildcards.
- `workflow_eval_exclusions(plan)` validates the `evals` mapping (currently only allowing `exclude`), checks for list-of-strings, pattern validity, and duplicates, and returns a tuple of patterns.
- `is_eval_route_excluded(route, exclusions, *, include_routes=())` evaluates `fnmatchcase(route, pattern)`.
- `validate_plan(plan)` invokes `workflow_eval_exclusions(plan)` whenever `load_plan()` runs.
- [`src/awd_builder/templates/workflow-plan.template.yaml`](file:///C:/Projects/awd-builder/src/awd_builder/templates/workflow-plan.template.yaml) documents `evals.exclude: []`.

We can generalize/share the validation and matching helpers in `lib.py` (e.g., `ROUTE_PATTERN` / `workflow_route_exclusions(plan, section)` / `is_route_excluded(...)` while keeping `workflow_eval_exclusions` and `is_eval_route_excluded` as thin wrappers or aliases for backward compatibility).

### 2. Sync Pipeline & Implications (`src/awd_builder/sync.py`)
- **`build_outputs(target, harnesses, *, active_agents_harness=None, exclusions=())`**:
  - **Agents** (`CANONICAL_AGENTS/*.md`): Currently iterates `sorted(agents_dir.glob("*.md"))`, loads overrides via `_agent_overrides`, and builds output via `_agent_output`.
    - Exclusion check should happen *before* `_agent_overrides` and `_agent_output` so excluded agents do not trigger override validation or fallback warnings (e.g., `pi` agent fallback warnings).
    - Both `agent/<source.stem>` and frontmatter `agent/<name>` (if `name` differs from filename, matching `evals.py` behavior) should be checked against `exclusions`.
  - **Commands** (`CANONICAL_COMMANDS/*.md`): Currently iterates `sorted(commands_dir.glob("*.md"))` and calls `_command_output`.
    - Exclusion check should happen before `_command_output` and before emitting `codex`/`antigravity`/`pi`/`github-copilot` fallback warnings.
    - Both `command/<source.stem>` and frontmatter `command/<name>` should be checked.
  - **Skills** (`CANONICAL_SKILLS`): Currently `_skill_outputs(harness, skills_dir)` walks `skills_dir.rglob("*")` indiscriminately.
    - A skill is identified by its directory containing `SKILL.md` (e.g., `.awd-builder/canonical/skills/<skill-name>/SKILL.md`), matching `evals.py` (`_populate_eval_workspace`).
    - When `skill/<skill-name>` matches `exclusions`, the entire skill directory (including `SKILL.md` and any helper files under `scripts/`, `references/`, etc.) must be excluded from `_skill_outputs`.
- **Callers of `sync_workflow` and `build_outputs`**:
  - [`src/awd_builder/sync.py`](file:///C:/Projects/awd-builder/src/awd_builder/sync.py) (`run`): Loads `workflow-plan.yaml` (or `app-workflow-plan.yaml`). Must pass `exclusions=workflow_sync_exclusions(plan)` for `workflow-plan.yaml` (both `--dry-run` and normal execution).
  - [`src/awd_builder/scaffold.py`](file:///C:/Projects/awd-builder/src/awd_builder/scaffold.py) (`run_scaffold`): Calls `sync_workflow` after scaffolding canonical files. Should pass `exclusions=workflow_sync_exclusions(plan)`.
  - [`src/awd_builder/enhance.py`](file:///C:/Projects/awd-builder/src/awd_builder/enhance.py) (`run`): Calls `sync_workflow` after enhancing a canonical file. Should pass `exclusions=workflow_sync_exclusions(workflow_plan)`.
  - [`src/awd_builder/switch.py`](file:///C:/Projects/awd-builder/src/awd_builder/switch.py) (`run`): Calls `build_outputs` (`--dry-run`) and `sync_workflow` (`reset=True`). Should pass `exclusions=workflow_sync_exclusions(plan)` when using `workflow-plan.yaml`.
  - [`src/awd_builder/app.py`](file:///C:/Projects/awd-builder/src/awd_builder/app.py): Uses `app-workflow-plan.yaml` (`load_app_plan`), which does not define `sync.exclude`; keeping `exclusions=()` as the default preserves compatibility.
  - [`src/awd_builder/evals.py`](file:///C:/Projects/awd-builder/src/awd_builder/evals.py): `eval_runtime_workspace` copies eval-visible canonical components into an isolated temp directory and runs `sync_workflow(workspace, [harness], ...)` without `sync.exclude` so evals can still test components that are visible to evals.

---

## Recommendations

1. **Schema in `workflow-plan.yaml`**:
   Add a top-level `sync` mapping parallel to `evals`:
   ```yaml
   # Canonical routes or wildcard patterns to omit when syncing to harnesses.
   # Use agent/<pattern>, skill/<pattern>, or command/<pattern>; for example, skill/speckit-*.
   sync:
     exclude: []
   ```
   Validate `sync` inside `validate_plan(plan)` using the same strict rules as `evals`:
   - `sync` must be a mapping (or `None`/omitted, treated as `{}`).
   - Only `exclude` is supported under `sync` (reject unknown keys with a clear `WorkflowError`).
   - `sync.exclude` must be a list of unique strings matching `agent/<pattern>`, `skill/<pattern>`, or `command/<pattern>` with lowercase kebab-case and `*` / `?` wildcards.
2. **Dry-run and Sync Output Visibility**:
   When components are skipped due to `sync.exclude`, print a concise summary (or list in `--dry-run`) so users can verify their wildcard patterns matched the intended components.
3. **Stale Manifest Outputs**:
   Document (and optionally note in CLI output when exclusions are active without `--reset`) that `awd-builder sync --reset` should be used to remove previously synced files for components that were newly added to `sync.exclude`.
4. **Documentation & Template Updates**:
   Update [`src/awd_builder/templates/workflow-plan.template.yaml`](file:///C:/Projects/awd-builder/src/awd_builder/templates/workflow-plan.template.yaml) and [`README.md`](file:///C:/Projects/awd-builder/README.md) with examples of `sync.exclude`.

---

## Risks & Challenges

1. **Previously Synced Files Remaining on Disk**:
   - *Risk*: Adding a component to `sync.exclude` stops future syncs from writing it, but any previously synced copy in `.claude/`, `.opencode/`, `.agents/`, etc. remains on disk unless `--reset` is passed.
   - *Mitigation*: Clearly document `--reset` behavior in `README.md` and template comments; optionally emit a hint when `sync.exclude` is non-empty and manifest-tracked files exist that are no longer in `outputs`.
2. **Skill Directory Matching Edge Cases**:
   - *Risk*: `_skill_outputs` currently uses `rglob("*")` on `CANONICAL_SKILLS`. If a skill directory contains non-`SKILL.md` assets (e.g., `scripts/`, `references/`) or nested directories, naive filtering on `SKILL.md` alone would still copy the supporting files.
   - *Mitigation*: Identify excluded skill directories by finding `SKILL.md` files under `CANONICAL_SKILLS` (matching `evals.py`'s `excluded_skill_dirs` approach) and skip every file whose relative path falls under an excluded skill directory.
3. **Frontmatter `name` vs. Filename Mismatch**:
   - *Risk*: An agent or command file `foo.md` might declare `name: bar` in YAML frontmatter. A user might write `agent/foo` or `agent/bar` in `sync.exclude`.
   - *Mitigation*: Check both `f"{kind}/{source.stem}"` and `f"{kind}/{name}"` (when frontmatter `name` is present), consistent with `evals.py`.
4. **Interaction Between `sync.exclude` and `evals.exclude`**:
   - *Risk*: A user might exclude a component in `sync.exclude` (so it isn't synced to harnesses in the repo) while forgetting to exclude it in `evals.exclude`, or intentionally want evals to test it in isolation.
   - *Mitigation*: Keep `sync.exclude` and `evals.exclude` independent. `eval_runtime_workspace` in `evals.py` continues to isolate based on `evals.exclude` only, and syncs the isolated workspace without `sync.exclude`.
5. **Consistency Across Commands**:
   - *Risk*: Updating only `sync.py` while forgetting `scaffold.py`, `enhance.py`, or `switch.py` would cause excluded components to be synced whenever those commands run.
   - *Mitigation*: Pass `exclusions=workflow_sync_exclusions(plan)` from all `workflow-plan.yaml` callers (`sync`, `scaffold`, `enhance`, `switch`).

---

## Tasks

1. [x] **Shared Plan Validation & Route Exclusion Helpers (`src/awd_builder/lib.py`)**
   - Extract shared route-exclusion validation (`workflow_route_exclusions(plan, section)`) and `is_route_excluded(route, exclusions, *, include_routes=())`.
   - Add `workflow_sync_exclusions(plan)` alongside `workflow_eval_exclusions(plan)`.
   - Call `workflow_sync_exclusions(plan)` in `validate_plan(plan)`.

2. [x] **Filter Outputs in Sync Engine (`src/awd_builder/sync.py`)**
   - Add `exclusions=()` keyword argument to `build_outputs` and `sync_workflow`.
   - Skip excluded agents (before `_agent_overrides` / `_agent_output`) and excluded commands (before `_command_output` and fallback warnings).
   - Update `_skill_outputs` to skip entire skill directories whose `skill/<dir-name>` matches `exclusions`.
   - Update `sync.run` to load `workflow_sync_exclusions(plan)` for `workflow-plan.yaml` and pass it to `build_outputs` (for `--dry-run`) and `sync_workflow`.
   - *Deviation*: Kept `sync` / `--dry-run` stdout format unchanged instead of adding a separate skipped-count line.

3. [x] **Propagate `sync.exclude` to Other Sync Callers**
   - Update [`src/awd_builder/scaffold.py`](file:///C:/Projects/awd-builder/src/awd_builder/scaffold.py) to pass `exclusions` to `sync_workflow` when non-empty.
   - Update [`src/awd_builder/enhance.py`](file:///C:/Projects/awd-builder/src/awd_builder/enhance.py) to pass `exclusions` to `sync_workflow` when non-empty.
   - Update [`src/awd_builder/switch.py`](file:///C:/Projects/awd-builder/src/awd_builder/switch.py) to pass `exclusions=workflow_sync_exclusions(plan)` to `build_outputs` and `sync_workflow` when using `workflow-plan.yaml`.
   - *Deviation*: `scaffold.py` and `enhance.py` pass `exclusions` to `sync_workflow` only when `exclusions` is non-empty so existing mock call-signature tests remain compatible.

4. [x] **Template, Documentation, and Version Bump**
   - Add `sync:\n  exclude: []` with explanatory comments to [`src/awd_builder/templates/workflow-plan.template.yaml`](file:///C:/Projects/awd-builder/src/awd_builder/templates/workflow-plan.template.yaml).
   - Document `sync.exclude` and `--reset` cleanup behavior in [`README.md`](file:///C:/Projects/awd-builder/README.md).
   - Bump `__version__` in [`src/awd_builder/__init__.py`](file:///C:/Projects/awd-builder/src/awd_builder/__init__.py) from `"0.2.0"` to `"0.2.1"`.

5. [x] **Tests**
   - Add unit tests in `tests/test_harness_plans.py` and `tests/test_sync.py` covering `sync.exclude` validation, exact & wildcard exclusion of agents/skills/commands, `--dry-run`, `--reset`, and `switch`.
   - Run the full test suite (`python -m unittest discover -s tests`) — 96 tests passed.
