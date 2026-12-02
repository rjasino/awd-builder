# awd-builder: Improvement Opportunities and Restructuring Notes

Companion to [architecture.md](architecture.md). Everything here was found by reading the code at version `0.2.2`; items marked **(verified)** were also confirmed by running or grepping the code. Nothing has been changed yet; this is a backlog to prioritize.

Priority legend: **P1** = incorrect or misleading today, **P2** = structural debt that slows change, **P3** = polish.

---

## 1. Correctness and stale content

| # | Pri | Finding | Where | Suggested fix |
| --- | --- | --- | --- | --- |
| 1 | P1 | **Dead branch (verified).** `_generated_fallback_skill_names` checks `parts[:2] == CANONICAL_SKILLS.parts`, but `CANONICAL_SKILLS` has 3 parts (`.awd-builder/canonical/skills`), and `len(parts) == 4` could never match a `SKILL.md` path at that depth. The manifest never records fallback skills under the canonical root anyway (they go to `.agents/skills/`). Fallbacks are only caught by the second loop, which derives names from current agents/commands. Fallbacks left over from a **deleted** agent/command are therefore not recognized. | `evals.py:109-132` | Look for `awd-agent-*`/`awd-command-*` paths in the manifest under `.agents/skills/` (or simply by name prefix), and add a test for a removed component. |
| 2 | P1 | **README and bundled docs still describe the old layout.** README says canonical files live in `.agents/agents`, `.agents/skills`, `.agents/commands` in several places (quick start, output-locations paragraph, `enhance` example `--file .agents/agents/planner.md`, eval init). The code uses `.awd-builder/canonical/...` (`.agents/` is only a legacy source and an output dir). The same stale paths are in `skills/eval-creator/SKILL.md` (Inputs/Steps) and `templates/workflow-plan.template.yaml` comments. The eval-creator skill is what the generator reads, so this can mislead it. | `README.md`, `skills/eval-creator/SKILL.md`, `templates/workflow-plan.template.yaml` | Replace with `.awd-builder/canonical/...`. Consider generating path text from `lib.CANONICAL_*` constants or adding a test that greps assets for stale paths. |
| 3 | P2 | Package docstring says "Scaffold Claude Code and OpenCode workflows"; `pyproject` and `cli.py` descriptions already list more. README prerequisites say the generator is "Claude Code or OpenCode" but Codex and Antigravity are supported. | `__init__.py`, `README.md` | Align wording; single source of truth for the harness list. |
| 4 | P2 | `docs/` is in `.gitignore` (together with `.agents`). Anything written to `docs/` (including this documentation, `plan.md`, `plans/`, `reports/`) is **untracked** and will not be committed. | `.gitignore` | Decide whether `docs/` should be versioned; if yes, drop the ignore rule. |
| 5 | P2 | `enhance` and `scaffold` run the generator in the **real project directory with write access**, and the "edit exactly one file" rule is only a prompt instruction. Other files can be modified silently. (`evals init`/`diagnose` already use an isolated temp workspace.) | `enhance.py`, `scaffold.py` | Snapshot-and-diff the tree after the call (or run in a temp workspace and copy back the one file), fail if anything else changed. |
| 6 | P3 | `app.supported_integrations` parses the `specify integration list` table by regex on box-drawing characters (`│`). Any output format change in Spec Kit breaks it. | `app.py:29,135` | Prefer a `--json` mode if available; otherwise add a clear error when zero rows parse. |
| 7 | P3 | Route exclusion is checked twice per component (by file stem and by frontmatter name) in several places. | `evals.py`, `sync.py` | One helper `component_routes(kind, path)` returning the candidate IDs. |

---

## 2. Dead or redundant code (all verified by grep)

- `scaffold.EXTERNAL_SKILLS` is an unused alias of `DEFAULT_EXTERNAL_SKILLS`.
- `scaffold.item_path(kind, name, tool)`: the `tool` parameter is unused (always called with `None`); `build_prompt(..., tool_name=None, ...)` also ignores `tool_name`.
- `scaffold.AGENT_FORMAT_HINTS` is a dict with a single key (`"canonical"`); it can be a constant string.
- `lib.is_eval_route_excluded` is a pure alias of `is_route_excluded`.
- `lib.run_codex_eval` duplicates the Codex branch of `run_agent`, differing only in always being read-only without a model argument. `evals.run_eval_harness` then special-cases Codex only to call it. `run_agent(..., write=False, model=None)` already produces the same command.
- `lib.run_agent` treats everything that is not `claude-code`/`codex`/`antigravity` as OpenCode through fall-through; adding a generator silently inherits the OpenCode command line.
- `lib.TOOLS["codex"|"antigravity"]` reuse the legacy `.agents/*` paths for `agents_dir`/`commands_dir`/`skills_dir`; `scaffold` creates those folders in the project even though canonical files do not live there.

---

## 3. Structural issues and proposed restructuring

### 3.1 Split the three oversized modules

| Module | Mixed responsibilities today | Proposed split |
| --- | --- | --- |
| `evals.py` (1095 lines) | CLI parsing, canonical inventory, temp-workspace isolation, prompts, routing execution, results JSON, Markdown rendering, failure analysis, drift detection | `evals/` package: `inventory.py` (catalog + fallback aliases), `workspace.py` (isolation), `cases.py` (`load_cases`, `parse_route`), `runner.py` (`_execute_routing_cases`), `report.py` (`save_results`, `save_summary`, drift), `diagnose.py`, `cli.py` (`register`, `init`, `run`, `diagnose`) |
| `sync.py` (757 lines) | Markdown/YAML/TOML serialization, override loading and validation, per-harness output mapping, active-harness policy, manifest I/O, legacy migration, conflict detection, CLI | `sync/` package: `formats.py` (frontmatter, TOML), `overrides.py` (read + validate), `harnesses/` (one module per harness), `manifest.py`, `migrate.py`, `engine.py` (`build_outputs`, `sync_workflow`), `cli.py` |
| `lib.py` (541 lines) | Constants, plan validation, route exclusion, state file, gitignore, subprocess runners | `constants.py`, `plan.py` (validation + accessors), `state.py`, `runner.py` (`run_agent`, `run_checked`, `find_executable`), `errors.py`; keep `lib.py` as a re-export shim during migration |

Splitting also removes the cross-module reach into private names: `evals` and `overrides` import `sync._markdown_parts`, `_component_name`, `_load_manifest`. Make those a public `canonical`/`formats` API.

### 3.2 Harness adapters instead of `if harness == ...` chains

`_agent_output`, `_command_output`, `_skill_outputs` and `build_outputs` each switch on harness name, and policy about the shared `.agents/` directory is scattered across `build_outputs` (several `if harness in (...) and not is_active_agents` branches). Adding a harness touches at least six places (see "Where to change things" in the architecture doc).

Proposed: a small adapter interface per harness, for example

```python
class HarnessAdapter:
    name: str
    uses_shared_agents_dir: bool
    def agent(self, component, overrides) -> Output | None: ...
    def command(self, component) -> Output | None: ...
    def skills_root(self) -> Path | None: ...
    def validate_overrides(self, overrides, path) -> None: ...
    def starter_override_hints(self) -> tuple[str, ...]: ...      # replaces overrides.HARNESS_HINTS
    def warnings(self, component_kind, component) -> list[str]: ...
```

`Output` carries destination, bytes, and flags (`fallback`, `needs_active_agents`) so the "active harness" filter becomes one generic rule in the engine rather than special cases. The registries `TOOLS`, `HARNESS_NAMES`, `WORKFLOW_HARNESS_NAMES`, `EVAL_HARNESS_NAMES`, `AGENTS_DIR_HARNESSES`, `HARNESS_ALIASES`, `SPEC_KIT_INTEGRATIONS`, and `HARNESS_HINTS` can then be derived from adapter metadata instead of being kept in sync by hand across `lib.py`, `sync.py` and `overrides.py`.

Likewise a `Generator` abstraction would replace the `run_agent` if-chain (claude/codex/antigravity/opencode), including the Antigravity JSON unwrapping.

### 3.3 Introduce a typed component model

Components are loosely-typed dicts (`{"kind", "name", "description", "path"}`) and are re-parsed from disk in several places (`sync._agent_overrides` parses the source only to get its name; `evals` re-parses; `enhance`/`overrides` have their own lookup). A single `Component` dataclass plus `load_canonical_components(target)` shared by sync, evals, overrides and enhance would remove duplicated scanning/exclusion logic and the per-call YAML reads (the same file is parsed repeatedly per harness in `build_outputs`).

### 3.4 Plan handling

- Workflow plan vs app plan is chosen by comparing the **file name** to `app-workflow-plan.yaml` in both `sync.run` and `switch.run`. Prefer an explicit field (or a plan-loader function returning a common `Plan` object with `harnesses`, `exclusions`, `generator`) so renamed plan files work and the two lazy imports of `app` can go away.
- Legacy fields (`tool`, `integration`) are handled inline in several accessors; isolate them in a normalization step run once at load time (plan -> normalized plan), then validate the normalized shape.
- Validation is imperative and spread across `validate_plan` plus helper functions. Consider a schema (e.g. dataclasses with explicit validators) so templates, README and validation share one definition of allowed fields.
- `plan["model"]` means "generator model", while agent-level `model` is a harness model; the same word with two meanings caused several special cases (OpenCode vs Antigravity formats). Consider renaming to `generator_model` with backward compatibility.

### 3.5 Output and logging

All modules `print` directly; `evals.eval_runtime_workspace` suppresses sync output with `redirect_stdout`, and tests capture stdout. A tiny reporter (`info`, `warn`, `step`) injected into commands would make output testable and quiet-able, and remove the stdout-redirect hack.

### 3.6 Error handling and exit codes

Every `run`/`init` repeats `try: ... except WorkflowError as e: print(f"error: {e}", file=sys.stderr); return 2`. A decorator or a single dispatcher in `cli.main` could own this. `evals run` has several early returns each printing the same error pattern.

### 3.7 Cross-platform and robustness

- `app.UV_INSTALL_COMMAND` pipes a remote script to a shell (`irm ... | iex`, `curl ... | sh`) automatically when `uv` is missing. This is convenient but worth gating behind a confirmation flag.
- Prompts for the OpenCode runner go through a temp file, others through stdin or argv. The Antigravity runner passes the whole prompt as an argv element, which can hit OS command-line length limits for large catalogs (Windows ~32k chars). Prefer stdin/file if `agy` supports it.
- `scaffold` generates components **sequentially** with a 900 s timeout each; large plans are slow. Independent components could be generated concurrently (agents/skills/commands are independent files).

---

## 4. Test coverage gaps

The suite is healthy (99 tests, all passing, CLIs mocked) but skews toward evals and sync. Areas with little or no direct coverage found by reading the test names:

- Dead-branch scenario in finding #1 (stale fallback skill for a removed component).
- `validate_plan` negative cases for `folders` (absolute / `..` paths) and for duplicate names across kinds.
- `ensure_gitignore_rules` variants (CRLF files, rule present without leading slash) beyond the basic idempotence test.
- `app` legacy `integration:` plans and the Spec Kit table parser (`supported_integrations`).
- `scripts/install.py` (no tests).
- No end-to-end test that runs the installed console script via `python -m awd_builder`.
- No lint/type-check configuration (`pyproject.toml` has no ruff/mypy/pytest settings). Adding `ruff` and type hints would pay off most in `sync.py`/`lib.py`.

---

## 5. Suggested order of work

1. Fix stale docs/paths (#2, #3) and decide on `docs/` ignore (#4): cheap, removes misleading guidance for both users and generator agents.
2. Remove dead code (section 2) and fix the fallback-skill detection bug (#1) with a regression test.
3. Make `sync`'s helpers public and extract `formats`/`manifest`/`migrate` modules (no behavior change, mostly moves).
4. Introduce `Component` dataclass and shared canonical loader (3.3).
5. Introduce harness adapters (3.2) one harness at a time; keep tests green after each.
6. Split `evals.py` (3.1) and unify the runner (`run_codex_eval` removal, generator abstraction).
7. Plan normalization/schema (3.4) and reporter/error decorator (3.5, 3.6).

Run `python -m unittest discover -s tests` after every step; the existing tests pin most output formats, which makes the adapter refactor relatively safe.
