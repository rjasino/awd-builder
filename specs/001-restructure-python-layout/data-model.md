# Data Model: Restructure Codebase

No runtime data schemas change. These are the structural entities the refactor manages.

## Package Area

| Field | Description |
|---|---|
| name | `cli`, `core`, `plan`, `sync`, `evals`, `scaffold`, `resources` |
| responsibility | One sentence; each module inside serves it |
| allowed_dependencies | Areas it may import (see rules) |
| max_module_lines | ~400 (FR-004) |

**Dependency rules** (validated by an automated test):
- `core` → imports nothing from other `awd_builder` areas.
- `plan`, `sync` → `core` only (`sync` may use `plan`).
- `scaffold`, `evals` → `core`, `plan`, `sync`.
- `cli` → any domain area; nothing imports `cli`.
- No module imports an underscore-prefixed name from another module (FR-003).

## Bundled Asset

| Field | Description |
|---|---|
| path | Under `src/awd_builder/resources/{templates,skills,commands}` |
| declared_in | `pyproject.toml` `package-data` |
| verified_by | `tests/test_package_data.py` loads each |

## Public Interface

| Item | Stability |
|---|---|
| `awd-builder` console command, subcommands, flags, exit codes | Unchanged |
| `python -m awd_builder` | Unchanged |
| `awd_builder.cli:main` | Unchanged |
| `awd_builder.__version__` | Single source |
| Old module paths (`lib`, `sync`, `evals`, `scaffold`, `app`, `overrides`, `switch`, `enhance`) | Shim re-exports for one release |

## Symbol Move Map (state transition: old module → new home)

| Old | New |
|---|---|
| `lib` constants/tables | `core.constants` |
| `lib.WorkflowError` | `core.errors` |
| `lib.load_yaml`, `write_template`, `ensure_gitignore_rules` | `core.fs` |
| `lib.load_state/save_state` | `core.state` |
| `lib.find_executable/run_checked/run_agent/run_codex_eval/_run` | `core.process` |
| `lib.normalize_harness_name`, `resolve_active_*` | `core.harnesses` |
| `lib.load_plan/validate_plan/check_*` | `plan.loader`, `plan.validation` |
| `lib.workflow_*`, `is_*_excluded`, `components` | `plan.exclusions` |
| `sync.*` | `sync.{markdown,overrides,outputs,manifest,engine}` |
| `evals.*` | `evals.{components,cases,runner,analysis,report}` |
| `scaffold.*`, `app.*` | `scaffold.{prompts,workflow,memory,app}` |
| `cli`, `*.register/run` | `cli.main`, `cli.commands.*` |
