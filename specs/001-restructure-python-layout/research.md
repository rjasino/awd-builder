# Research: Restructure Codebase to Standard Python Layout

All Technical Context items were resolvable from the repository; no NEEDS CLARIFICATION remained.

## R1: How to keep tests valid when functions move (mock.patch targets)

- **Finding**: Tests patch names *where they are looked up* (`awd_builder.lib._run`, `awd_builder.evals.run_agent`, `awd_builder.scaffold.find_executable`, `awd_builder.app.run_checked`). A re-export shim at the old path does **not** redirect these patches to the moved code.
- **Decision**: Update patch targets to the new module paths as each package moves (allowed by spec: "only import paths may change"). Keep shims only for importers, not for patching.
- **Rationale**: Patching the new location is what actually isolates the code under test; preserves hermeticity (constitution II).
- **Alternatives**: Keep patching old paths via shims (silently stops mocking → tests may spawn real CLIs); rejected as unsafe.

## R2: Safety net before moving code

- **Decision**: Before any move, add (a) a golden-output test that runs `sync` for every harness on a sample plan in a temp dir and compares generated trees to committed fixtures, and (b) a package-data test asserting templates/skills/commands load.
- **Rationale**: Existing tests are unit-level; byte-identical output (SC-002) needs an explicit check. Constitution IV already requires an asset-load test.
- **Alternatives**: Rely on current suite only — rejected, output regressions across 7 harnesses are the project's stated risk.

## R3: Package layout

- **Decision**: `src/awd_builder/{cli,core,plan,sync,evals,scaffold,resources}` as in plan.md. `core` holds only dependency-free items (errors, constants, fs/state/process helpers) and MUST NOT import other awd_builder packages. Dependency direction: `cli → scaffold/evals/sync/plan → core`.
- **Rationale**: Matches typical Python app layering; breaks the current cycle where `overrides` and `evals` import private helpers (`_component_name`, `_markdown_parts`) from `sync` by exposing them publicly in `sync.markdown`.
- **Alternatives**: Flat `services/models/utils` layout (generic names hide purpose); keep flat but split files (does not group related code).

## R4: Bundled resource location and loading

- **Decision**: Move `templates/`, `skills/`, `commands/` under `resources/`; resolve via `Path(__file__)` anchored constant in `core.constants` (existing pattern), update `package-data` globs in `pyproject.toml`, add `__init__.py`-free data dirs listed in package-data.
- **Rationale**: Keeps current `pathlib`-based loading (no new dependency such as `importlib.resources` behavior differences on 3.9).
- **Alternatives**: `importlib.resources.files` (needs care for 3.9 zip-safety; no benefit for pipx installs). Leave assets at package root (clutters the package root).

## R5: Backward compatibility of old import paths

- **Decision**: Replace old modules with shims that `from <new> import *` plus explicit names for formerly private helpers still imported by tests; emit no warnings in this release; document deprecation; remove in next MAJOR.
- **Alternatives**: Delete immediately (breaking); warnings via `DeprecationWarning` (noise, optional later).

## R6: Sequencing for green-at-every-step (FR-011)

- **Decision**: Order: safety-net tests → `core` → `plan` → `sync` → `scaffold` → `evals` → `cli` split → resources move → tests mirror → docs/constitution amendment/`.gitignore` fix. Each step is one commit; run full suite after each.
- **Rationale**: Lowest-level packages first so higher layers import from final locations.

## R7: Tooling

- **Decision**: Adopt `ruff` configuration in `pyproject.toml` as an *optional dev* extra (constitution allows; not a runtime dependency); add `import-linter`-style check as a simple test asserting `core` imports nothing from sibling packages and no cross-module private imports (SC-006).
- **Alternatives**: Skip tooling (SC-006 unverifiable).
