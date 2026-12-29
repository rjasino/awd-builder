# awd-builder: Architecture and Code Guide

Audience: contributors who want to understand how the code works before changing or restructuring it. For installation and day-to-day usage, see the [README](../README.md). For known problems and refactoring ideas, see [improvement-opportunities.md](improvement-opportunities.md).

Documented against version `0.6.1` (`src/awd_builder/__init__.py`). Verified by running the test suite (`python -m unittest discover -s tests -t .`, 305 tests).

---

## 1. What the tool does

`awd-builder` keeps **one canonical definition** of an agent workflow (agents, skills, commands) and projects it into the native formats of several AI coding harnesses.

```mermaid
flowchart LR
    plan["workflow-plan.yaml<br/>(what to build)"] --> scaffold
    scaffold["scaffold run<br/>(generator CLI authors files)"] --> canon[".awd-builder/canonical/<br/>agents, skills, commands"]
    canon --> sync["sync engine<br/>(sync.py)"]
    overrides[".awd-builder/overrides/<br/>per-harness agent metadata"] --> sync
    sync --> out["Harness outputs<br/>.claude/ .opencode/ .codex/ .cursor/<br/>.github/ .pi/ .agents/"]
    sync --> manifest[".awd-builder/sync-manifest.json"]
    canon --> evals["evals<br/>(routing tests)"]
```

Key vocabulary:

| Term | Meaning |
| --- | --- |
| **Blueprint** | `blueprint.yaml`. Domain-only SOP extraction produced by `scaffold interview` and reconciled by `blueprint sync`. |
| **Plan** | `workflow-plan.yaml` (workflow, synthesized from `blueprint.yaml` or `--template`) or `app-workflow-plan.yaml` (Spec Kit app). |
| **Canonical** | The harness-neutral Markdown source of truth in `.awd-builder/canonical/{agents,skills,commands}`. |
| **Generator** | The CLI used to *author* canonical files: `claude-code`, `opencode`, `codex`, `antigravity`. |
| **Harness** | An output target the workflow is synced to: `opencode`, `claude-code`, `codex`, `github-copilot`, `pi`, `cursor`, `antigravity`. |
| **Eval harness** | A harness the routing evals can actually run against: `opencode`, `claude-code`, `codex`, `antigravity`. |
| **Route** | A canonical component ID of the form `agent/<name>`, `skill/<name>`, `command/<name>` (or `none`). Used by exclusions and evals. |
| **Fallback skill** | A skill named `awd-agent-<name>` / `awd-command-<name>` emitted when a harness has no native agent/command concept. |
| **Active harness** | The one harness allowed to write the shared `.agents/` directory (see §6.3). |

---

## 2. Repository layout

```
awd-builder/
├── pyproject.toml              # setuptools build; entry point awd-builder = awd_builder.cli:main
├── README.md                   # user-facing usage and contributor setup docs
├── scripts/install.py          # pipx install/upgrade helper keyed on __version__
├── src/awd_builder/
│   ├── __init__.py             # __version__ (single source for version; read by pyproject + install.py)
│   ├── __main__.py             # python -m awd_builder
│   ├── cli/                    # argparse root + thin command dispatchers
│   │   ├── main.py             # build_parser(), main()
│   │   └── commands/           # scaffold, blueprint, app, enhance, evals, sync, switch, overrides, runs
│   ├── core/                   # dependency-free primitives (constants, errors, fs, harnesses, process, report, state, terminal, trace)
│   ├── plan/                   # blueprint.yaml / workflow-plan.yaml loading, model, validation, exclusions
│   ├── sync/                   # capabilities, components, engine, enhance, gates, manifest, markdown, outputs, overrides
│   ├── evals/                  # analysis, cases, components, outcomes, report, runner, workflows
│   ├── scaffold/               # app, blueprint_*, enhance*, interview*, manifest, memory, prompts, reconcile, scripts, sop_ingest, workflow
│   └── resources/              # bundled non-Python assets (templates/ + presets/, skills/, commands/)
├── tests/                      # mirrors src/awd_builder/ (cli/, core/, plan/, sync/, evals/, scaffold/, fixtures/)
└── docs/                       # this documentation
```

### 2.1 Dependency rules & where to add things

- **Dependency direction**: `cli` → `{scaffold, evals, sync, plan, core}`; `{scaffold, evals}` → `{sync, plan, core}`; `{plan, sync}` → `core`; `core` imports nothing from sibling `awd_builder` packages.
- **No private cross-imports**: modules never import underscore-prefixed names from other modules.
- **Where to add**:
  - **New harness**: add a `HarnessSpec` in `core/harnesses.py` (`HARNESS_SPECS`), output formatting in `sync/outputs.py`, and golden/parity tests.
  - **New custom builder skill**: add the skill directory under `resources/skills/<name>/` and register `<name>` in `CUSTOM_BUILDER_SKILLS` (`core/constants.py`).
  - **New CLI subcommand**: add a thin parser/dispatcher in `cli/commands/<name>.py`, register it in `cli/main.py`, and put domain logic in the matching package.
  - **New eval check or report field**: update `evals/cases.py`, `evals/outcomes.py`, `evals/runner.py`, or `evals/report.py`.

---

## 3. Entry point and command surface

`cli/main.py: build_parser()` creates one `argparse` parser and lets each command module in `cli/commands/` add its own sub-parser through a `register(subparsers)` function. Every action sets `set_defaults(func=...)`; `main()` calls `args.func(args)` and returns its exit code.

Special case in `main()`: the legacy form `awd-builder evals <project>` is rewritten to `evals run <project>` unless the second token is `init`, `run`, `diagnose`, `-h`, `--help`.

| Command | Module / function | Purpose |
| --- | --- | --- |
| `scaffold interview [path] [--sop-file]` | `cli.commands.scaffold.run_interview_cmd` | Extract a domain-only SOP `blueprint.yaml` from SOP files or Q&A. |
| `blueprint sync [path]` | `cli.commands.blueprint.run_sync` | Detect SOP source drift and update `blueprint.yaml`'s `sop:` section. |
| `scaffold init [path] [--force]` | `cli.commands.scaffold.run_init` | Synthesize `workflow-plan.yaml` from `blueprint.yaml` or a `--template` preset. |
| `scaffold run [path] [--plan] [--dry-run]` | `cli.commands.scaffold.run` -> `scaffold.workflow.scaffold` | Create folders, install helper/builder skills, author components with the generator, sync. |
| `scaffold runtime [path] [--runtime R] [--script S] [--plan] [--dry-run]` | `cli.commands.scaffold.run_runtime` | Change script runtime (`python`, `shell`, or `node`) on an already-scaffolded workflow without touching agents, skills, or commands. |
| `app init` / `app run` | `cli.commands.app.run_init` / `run` | Same pattern for a Spec Kit application. |
| `sync [path] [--plan] [--force] [--dry-run] [--reset]` | `cli.commands.sync.run` -> `sync.engine.sync_workflow` | Ensure planned folders, reconcile `external_skills` (workflow plans), and project canonical files to harness outputs. |
| `switch <harness> [path] [--plan] [--force] [--dry-run]` | `cli.commands.switch.run` | Change the active `.agents/` harness, then `sync --reset`. |
| `enhance [path] [--request TEXT \| --instructions M] [--scope S] [--file F]` | `cli.commands.enhance.run` -> `scaffold.enhance` | Non-destructively enhance across `auto`, `process`, `plan`, or `component` scope (`--blueprint`, `--sop-file`, `--workflow-plan`, `--approve`/`--yes`, `--force`, `--prune`, `--dry-run`), then sync. |
| `overrides --harness H --agent A` | `cli.commands.overrides.run` | Write a commented starter override YAML. |
| `evals init` / `evals run --harness H` / `evals diagnose` | `cli.commands.evals` | Generate cases, run routing/outcome tests, analyze failures. |
| `runs` | `cli.commands.runs` | Log and summarize workflow run traces. |

**Conventions shared by every command handler**

- Signature `fn(args) -> int`. Returns `0` success, `2` for any handled error (`WorkflowError`/`OSError` printed as `error: ...` on stderr). `evals run` additionally returns `1` when routing cases fail.
- `path` is a positional that defaults to `.` and is `.resolve()`d into `target`.
- `--dry-run` is supported on `scaffold run`, `app run`, `sync`, `switch`, `enhance`, `evals init`, `evals run`.
- The only custom exception is `core.errors.WorkflowError`; it is the control-flow mechanism for "user-facing failure".

---

## 4. `core/` & `plan/`: shared foundation

Shared constants, errors, filesystem/process helpers, reporting, and state live in `core/`, while `blueprint.yaml` / `workflow-plan.yaml` loading, model normalization, validation, and exclusion helpers live in `plan/`.

### 4.1 Constants and registries

- **File names**: `PLAN_FILE`, `BLUEPRINT_FILE`, `APP_PLAN_FILE`, `EVAL_FILE = evals/routing.yaml`, `OUTCOME_EVAL_FILE = evals/outcomes.yaml`, `STATE_FILE = .awd-builder/state.json`, `MEMORY_FILE = .awd-builder/memory/memories.json`, `PROFILE_FILE = .awd-builder/memory/profile.json`, `TRACE_FILE = .awd-builder/runs/trace.jsonl`.
- **Canonical paths & manifests** (relative `Path`s): `CANONICAL_ROOT = .awd-builder/canonical` with `agents/`, `commands/`, `skills/`, `scripts/`, `gates/`, and `onboarding.yaml` (SOP workflows), plus `CANONICAL_MANIFEST = .awd-builder/canonical-manifest.json` and `EXTERNAL_SKILLS_MANIFEST = .awd-builder/external-skills-manifest.json`. The `LEGACY_CANONICAL_*` constants are the old `.agents/{agents,commands,skills}` locations (also the real output location for `.agents/` harnesses).
- **Package asset paths**: `PACKAGE_DIR`, `RESOURCES_DIR`, `PLAN_TEMPLATE`, `PLAN_PRESETS` (`general`, `operations`, `research`, `software`), `APP_PLAN_TEMPLATE`, `EVAL_CREATOR_DIR`, `MEMORY_SKILL_DIR`, `MEMORY_COMMAND_FILE`, `TRACE_SKILL_DIR`, `ENHANCE_SKILL_DIR`, `ENHANCE_COMMAND_FILE`.
- **`HARNESS_SPECS`** (`core/harnesses.py`): single source of truth from which `HARNESS_NAMES`, `WORKFLOW_HARNESS_NAMES`, `HARNESS_ALIASES`, `AGENTS_DIR_HARNESSES`, `HARNESS_CAPABILITIES`, `SPEC_KIT_INTEGRATIONS`, and `HARNESS_HINTS` are derived.
- **`TOOLS`**: registry of the four *generators* (`claude-code`, `opencode`, `codex`, `antigravity`) with `label`, `cli` executable, `skills_agent` (the `-a` value for `npx skills add`), and the native `agents_dir` / `commands_dir` / `skills_dir`.
- **Harness sets** (these are easy to confuse):

  | Constant | Members | Used for |
  | --- | --- | --- |
  | `HARNESS_NAMES` | opencode, claude-code, codex, github-copilot, pi, cursor | App plans (Spec Kit integrations) |
  | `WORKFLOW_HARNESS_NAMES` | `HARNESS_NAMES` + antigravity | Workflow plans, `switch`, `overrides` |
  | `GENERATOR_NAMES` | keys of `TOOLS` | `generator` field |
  | `EVAL_HARNESS_NAMES` | opencode, claude-code, codex, antigravity | `evals run --harness` |
  | `AGENTS_DIR_HARNESSES` | antigravity, opencode, codex, github-copilot, pi | Harnesses that read the shared `.agents/` dir |
  | `HARNESS_ALIASES` | `agy` -> `antigravity` | CLI input normalization |

- `ANTIGRAVITY_AGENT_MODELS = (inherit, flash, pro)`; `DEFAULT_EXTERNAL_SKILLS` = `skill-creator` (anthropics/skills) and `command-creator` (softaworks/agent-toolkit).
- `CUSTOM_BUILDER_SKILLS = ("eval-creator",)`: single central registry driving canonical skill installation during `scaffold run`, default route exclusions (`DEFAULT_EXCLUDED_ROUTES`), and package-data checks.
- `SCRIPT_RUNTIMES = ("python", "shell", "node")`, `DEFAULT_SCRIPT_RUNTIME = "shell"`, `GATE_KINDS = ("script", "approval")`, `GATE_PHASES = ("before", "after")`, `GATE_FAIL_ACTIONS = ("block", "escalate")`.

### 4.2 Plan validation

`load_plan(path)` = `load_yaml` + `validate_plan`. `validate_plan` enforces:

1. `name` present; `harnesses` valid, non-empty, unique (legacy `tool:` is accepted and mapped to one harness *and* the generator).
2. `generator` in `GENERATOR_NAMES` (defaults to `tool`, then `claude-code`).
3. `default_harness` (optional) must be in `harnesses` (aliases normalized).
4. `evals.exclude`, `sync.exclude` (`workflow_route_exclusions`), `external_skills` (`workflow_external_skills`). `workflow_eval_exclusions` and `workflow_sync_exclusions` merge `_default_excluded_routes(plan)` (`DEFAULT_EXCLUDED_ROUTES` + `skill/<external_skill>`) with explicit exclusions (`workflow_explicit_eval_exclusions` / `workflow_explicit_sync_exclusions`), while `workflow-memory` and `/memory` remain included.
5. Top-level `model`: OpenCode generator requires `provider/model[#variant]`, others any non-empty string.
6. `folders`: relative, no `..`.
7. `agents` / `skills` / `commands`: each entry needs `name` (kebab-case, unique across all kinds) and `description`; `model` is allowed on agents only and is checked against OpenCode and Antigravity formats when those harnesses are targeted.

Route exclusion patterns are validated by `EVAL_ROUTE_PATTERN` and matched with `fnmatchcase` in `is_route_excluded(route, exclusions, include_routes=())`. `is_eval_route_excluded` is a thin alias of it.

### 4.3 Local state and gitignore

- `load_state` / `save_state`: read/write `.awd-builder/state.json` (currently only `{"active_harness": ...}`).
- `resolve_active_harness(target, harnesses, plan)`: state file -> plan `default_harness` -> `harnesses[0]`.
- `resolve_active_agents_harness(...)`: the active harness if it is in `AGENTS_DIR_HARNESSES`, else the first harness in the list that is, else `None`.
- `ensure_gitignore_rules(target, [(comment, rule)])`: append-only, idempotent `.gitignore` edit. `scaffold.memory.ensure_gitignore()` ignores private memory (`/.awd-builder/memory/`), active harness state (`/.awd-builder/state.json`), run traces (`/.awd-builder/runs/`), local sync/external-skills manifests (`/.awd-builder/sync-manifest.json`, `/.awd-builder/external-skills-manifest.json`), and generated harness outputs (`/.agents/`, `/.claude/`, `/.codex/`, `/.opencode/`, `/.cursor/`, `/.pi/`, `/.github/agents/`, `/.github/prompts/`). Only those `.github/` subfolders are ignored so CI workflows stay tracked.

### 4.4 Agent CLI runner

`run_agent(tool_name, prompt, cwd, *, write, timeout, model=None, agent="build")` is the **only** place that invokes a generator CLI. It returns `(returncode, stdout, stderr)`.

| Generator | Command shape | Prompt delivery | Write control |
| --- | --- | --- | --- |
| `claude-code` | `claude -p --permission-mode {acceptEdits\|plan} [--model M]` | stdin | permission mode |
| `codex` | `codex exec --sandbox {workspace-write\|read-only} --ephemeral --skip-git-repo-check [--model M] -` | stdin | sandbox |
| `antigravity` | `agy -p <prompt> --output-format json --mode {accept-edits\|plan} [--model M]` | argv; JSON response parsed and unwrapped (`status == SUCCESS`, `response` string) | mode |
| `opencode` (fallthrough branch) | `opencode run [--agent build] [--auto] [--model M] --file <tmp prompt.md> "Follow the attached instructions."` | temp file | `--auto` |

`_run` wraps `subprocess.run` with UTF-8 decoding and converts `TimeoutExpired` into `WorkflowError`. `run_checked` is the strict variant used for installers (raises on non-zero exit and includes the last 800 chars of output). `run_codex_eval` is a separate Codex-only read-only runner. `validate_eval_harness_installed` checks the CLI is on `PATH` before evals run.

### 4.5 Misc

`load_yaml`, `write_template`, `check_folders`, `check_model`, `check_opencode_model`, `components(plan)` (yields `(singular_kind, item)`), `find_executable`.

---

## 5. Commands in detail

### 5.1 `scaffold` (`scaffold/workflow.py`)

`scaffold(plan, target, dry_run)` runs these steps in order:

1. **SOP approval check**: if `plan.sop` is present and not `--dry-run`, require `sop.blueprint_approved: true`.
2. **Reserved names**: reject `workflow-memory`, `memory`, `workflow-enhance`, and `enhance` (built-ins).
3. **Folders**: plan `folders` + canonical dirs + the generator's native dirs + `.awd-builder/memory`.
4. **External skills**: calls `sync.engine.ensure_external_skills(target, plan, harnesses=harnesses, dry_run=dry_run, strict=True)` so missing declared external skills are staged once and copied into every resolved target directory across configured harnesses (and the generator's `skills_dir` if different). Failures are fatal during scaffolding (`strict=True`).
5. **Custom builder skills** (`CUSTOM_BUILDER_SKILLS`): for each registered skill (currently `eval-creator`), copies missing files from `resources/skills/<name>/` into `.awd-builder/canonical/skills/<name>/`. Never overwrites existing files.
6. **Built-in runtime skills & commands**: installs `workflow-memory` + `/memory` (`install_memory_files`, initializes `memories.json` and gitignore rules), `workflow-onboarding` + `/onboard` + canonical `onboarding.yaml` + `profile.json` for **SOP workflows only** (`install_onboarding_files`), `workflow-enhance` + `/enhance` (`install_enhance_files`), and `workflow-trace` (copied into canonical skills when not `--dry-run`).
7. **Scripts & gates**: `scaffold_scripts_and_gates` generates starter script and gate files under `.awd-builder/canonical/{scripts,gates}/` tracked in `canonical-manifest.json`, and prints warnings for unreferenced scripts.
8. **Components**: for every agent/skill/command in the plan, `build_prompt(...)` produces a generator prompt and target canonical path. Existing files are kept (idempotent re-runs). Missing or eligible files run through `_run_guarded_agent`, which snapshots the project tree before and after invoking `run_agent` to fail if unexpected files change or symlinks are traversed. Failures are collected and raised together at the end.
9. **Sync**: `sync_workflow(target, harnesses, active_agents_harness=..., exclusions=...)`.

Prompt construction by kind: agents embed the mandatory `MEMORY_AGENT_POLICY` text, relevant script/gate references, and optional model frontmatter hint; skills point at `skill-creator`; commands point at `command-creator` and require `$ARGUMENTS`. All prompts end with "write exactly one file ... do not ask questions".

`--dry-run` prints every prompt and performs no writes or CLI calls (it reports the `npx` command it would run).

### 5.2 `app` (`app.py`)

Scaffolds a GitHub Spec Kit application. Flow in `scaffold(plan, target, dry_run)`:

1. `ensure_tools`: install `uv` via the official installer if missing, then `uv tool install --upgrade specify-cli`, add the uv bin dir to `PATH`.
2. `check_integration`: run `specify integration list` in a temp dir and parse the table (`INTEGRATION_ROW` regex over box-drawing characters; fragile if Spec Kit changes its output).
3. `create_folders`.
4. `setup_speckit`: `specify init --here --integration <first> --force --non-interactive` if `.specify/` is absent; otherwise inspect state via `integration status --json` / `extension list --json` and install only what is missing. Extensions (`assess`, `bug`) are registered only for the *active* integration, hence the `integration use` dance for multi-harness plans.
5. If the plan lists `harnesses`: `ensure_canonical_layout` + `sync_workflow`.

Harness names map to Spec Kit integration keys through `sync.SPEC_KIT_INTEGRATIONS` (e.g. `claude-code -> claude`, `cursor -> cursor-agent`, `github-copilot -> copilot`). Legacy `integration:` plans are supported (`app_harnesses` reverse-maps them; a custom unknown integration has no sync adapter).

### 5.3 `sync` (`sync/engine.py`): the translation engine

This is the core of the project. For workflow plans, `cli/commands/sync.py` calls `ensure_external_skills(..., strict=False)` before `sync_workflow`:

- Resolves deduplicated target skill directories across all configured harnesses (plus the generator's `skills_dir` if different).
- Tracks tool-installed paths in `.awd-builder/external-skills-manifest.json` (separate from `sync-manifest.json`).
- Installs missing declared, non-excluded external skills by running `npx --yes skills add ...` inside a temporary staging directory once per skill, then copying into every missing target directory.
- Uninstalls only tool-tracked paths whose skill was removed from `external_skills`, matched an explicit `sync.exclude` pattern, or belonged to a removed harness directory. Unmanaged directories are never deleted.
- Validates every destination path against escapes and symlinks.
- On `sync` (`strict=False`), an unavailable `npx` or failed download emits a warning and canonical sync proceeds; on `scaffold run` (`strict=True`), it raises a `WorkflowError`.

See §6 for the canonical sync algorithm.

### 5.4 `switch` (`switch.py`)

Changes which harness owns the shared `.agents/` directory. Steps: validate harness is in the plan, `ensure_canonical_layout`, add gitignore rules, `save_state({"active_harness": harness})`, then `sync_workflow(..., reset=True)` so previously generated outputs from the old active harness are removed and regenerated. If the new harness is not an `.agents/` harness, the active `.agents/` harness is recomputed from the plan. Supports both workflow and app plans (selected by plan file name).

### 5.5 `enhance` (`scaffold/enhance.py` and `sync/enhance.py`)

Unified non-destructive entry point supporting `--scope {auto,process,plan,component}` with either inline `--request` or Markdown `--instructions`:

- `process`: incrementally updates `blueprint.yaml` (optionally ingesting `--sop-file` inputs), patches affected entries in `workflow-plan.yaml`, patches affected canonical files, and syncs.
- `plan`: incrementally updates `workflow-plan.yaml`, reconciles added/modified canonical files (protecting `customized`/`manual` files in `canonical-manifest.json` unless `--force`; keeping removed files unless `--prune`), and syncs.
- `component`: patches one or more canonical files under `.awd-builder/canonical/{agents,skills,commands,scripts,gates}` (with `--file` accepting direct targets, including legacy `.agents/...` remap) and syncs.

### 5.6 `overrides` (`overrides.py`)

Writes `.awd-builder/overrides/<harness>/agents/<agent>.yaml` containing only commented hints (`HARNESS_HINTS`). Refuses to overwrite. Agent lookup (`_find_agent`) matches frontmatter `name` or file stem. The override *consumption* logic lives in `sync._agent_overrides` (§6.5).

### 5.7 `evals` (`evals.py`)

Routing evals test one thing: given a prompt and a catalog of canonical components, does the harness pick the right `agent/skill/command` (or `none`)?

```mermaid
sequenceDiagram
    participant U as User
    participant I as evals init
    participant R as evals run
    participant D as diagnose
    U->>I: evals init
    I->>I: copy canonical components to temp workspace
    I->>I: generator writes evals/routing.yaml (eval-creator skill)
    I->>I: load_cases validates against catalog, then copy back
    U->>R: evals run --harness H
    R->>R: load canonical inventory, snapshot sha256 of every component
    R->>R: eval_runtime_workspace (temp copy + sync if needed)
    loop each case
        R->>R: run_agent(H, ROUTING_PROMPT, write=False)
        R->>R: parse_route(stdout) -> compare to expected
    end
    R->>R: write evals/results.json and results.md
    R->>D: (on failures) analyze_in_isolation via generator
    U->>D: evals diagnose (re-analyze saved results)
```

Main building blocks:

- **Inventory**: `load_canonical_components` scans canonical agents, skills (`**/SKILL.md`, ID = directory name) and commands, applies `evals.exclude`, ignores sync-generated fallback skills, and rejects duplicate routes. Descriptions come from frontmatter; agents/skills require one.
- **Isolation**: `_populate_eval_workspace` builds a temp directory with only eval-visible canonical files plus a *sanitized* plan (`name`, `generator`, `harnesses`, `evals.exclude` only; the plan's component lists are intentionally dropped because they can be stale). It refuses symlinks. Used by `init` (includes `skill/eval-creator`), `diagnose`, and `run`.
- **Runtime workspace** (`eval_runtime_workspace`): `evals run` executes in the real project unless isolation is needed (`workflow_explicit_eval_exclusions(plan)` is non-empty, `_has_excluded_canonical_components` finds canonical files on disk matching `workflow_eval_exclusions(plan)`, or the harness reads `.agents/` but is not the active `.agents/` harness). In that case it syncs only the chosen harness into a temp copy (stdout suppressed) and runs there.
- **Prompting**: `ROUTING_PROMPT` includes the catalog and the request and demands a single `ROUTE: kind/name` or `ROUTE: none` line. `parse_route` takes the **last** regex match. `_fallback_route_aliases` maps `skill/awd-agent-x` -> `agent/x` and `skill/awd-command-x` -> `command/x` so fallback skills are scored as their canonical route.
- **Case validation** (`load_cases`): non-empty `cases`; unique ids; non-empty prompt; `expected` matches `EXPECTED_PATTERN` and exists in the catalog (or `none`).
- **Results**: `save_results` writes `evals/results.json` (format `awd-builder-routing-eval-results`, version 1, SHA-256 snapshots of each component and of the eval file); `save_summary` writes `evals/results.md` with failure analysis and a case table.
- **Diagnosis**: `build_analysis_prompt` + `analyze_in_isolation` ask the generator (read-only) to explain failures. `diagnose` validates the results file and emits "context notes" when components, exclusions, generator settings, or the eval file drifted since the run (`component_drift`).

Eval-time model: the harness runs with `model=None` (its own configured default); the plan's `model` applies to the generator only.

---

## 6. The sync engine in depth

### 6.1 Pipeline

```mermaid
flowchart TD
    A["sync_workflow(target, harnesses, force, reset, active, exclusions)"] --> B["ensure_canonical_layout<br/>(one-time migration from .agents/)"]
    B --> C["build_outputs -> {relative path: bytes}, warnings"]
    C --> D["load previous manifest"]
    D --> E{"conflict check<br/>per output file"}
    E -- "unmanaged or edited by user, and not force" --> X["raise WorkflowError(conflicts)"]
    E -- ok --> F{"reset?"}
    F -- yes --> G["delete every manifest-tracked file"]
    F -- no --> H
    G --> H["write outputs, record sha256"]
    H --> I["write .awd-builder/sync-manifest.json"]
    I --> J["print summary and de-duplicated warnings"]
```

`build_outputs` is pure with respect to the destination tree (it only reads canonical sources and overrides), which is what lets `--dry-run`, `switch --dry-run` and the eval workspace reuse it.

### 6.2 Output mapping

Sources are parsed by `_markdown_parts` (YAML frontmatter between `---` lines + body). `_yaml_frontmatter` re-serializes with each value JSON-encoded (valid YAML) and skips `None` values.

**Agents** (`_agent_output`):

| Harness | Output | Notes |
| --- | --- | --- |
| claude-code | `.claude/agents/<n>.md` | `name`, `description`, optional `model`, `skills` (auto-adds `workflow-memory` when the body mentions it) |
| opencode | `.opencode/agents/<n>.md` | `description`, `mode: subagent`, optional validated `model` |
| codex | `.codex/agents/<n>.toml` | TOML with `developer_instructions` = body |
| github-copilot | `.github/agents/<n>.agent.md` | |
| cursor | `.cursor/agents/<n>.md` | |
| antigravity | `.agents/agents/<n>.md` | active `.agents/` harness only |
| pi | `.agents/skills/awd-agent-<n>/SKILL.md` | fallback skill; warning that subagent/model behavior is lost |

**Commands** (`_command_output`): claude-code `.claude/commands/<n>.md`; cursor `.cursor/commands/<n>.md`; opencode `.opencode/commands/<n>.md`; github-copilot `.github/prompts/<n>.prompt.md`; pi `.pi/prompts/<n>.md` (body only); codex and antigravity get a fallback skill `.agents/skills/awd-command-<n>/SKILL.md`. Warnings are emitted for every fallback and for `$ARGUMENTS` placeholders that may not expand.

**Skills** (`_skill_outputs`): the whole canonical skill directory tree is copied byte-for-byte (only `SKILL.md` frontmatter is normalized, and only if it has both `name` and `description`). Destination: `.claude/skills` for claude-code, `.cursor/skills` for cursor, `.agents/skills` for the `.agents/` harnesses. Skills matching `sync.exclude` (and their whole directory) are skipped.

**Mirroring**: skills that were generated as fallbacks for Pi agents are also copied into `.claude/skills` / `.cursor/skills` when those harnesses are selected.

**Gates & capabilities**: `sync/gates.py` matches gate `applies_to` patterns against `agent/<name>` and `command/<name>` routes and appends a `## Mandatory Gates` section into rendered outputs (canonical `scripts/` and `gates/` directories are not copied into harness folders). When `.awd-builder/canonical/onboarding.yaml` exists with `required: true`, `load_onboarding_gate()` adds a synthetic `require-onboarding` gate applied to `agent/*` and `command/*` (exempting `command/onboard` and `command/memory`). When `required: false`, no blocking gate is injected. `sync/capabilities.py` renders capability warnings/reports (`format_capability_report`).

### 6.3 The "active `.agents/` harness" concept

Antigravity, OpenCode, Codex, GitHub Copilot and Pi all read the shared `.agents/` directory, but several of them write *different content* to the same paths (for example Antigravity agents vs. fallback skills). To avoid collisions only one harness at a time is allowed to emit `.agents/` files:

- Chosen by `resolve_active_agents_harness` (state file -> plan `default_harness` -> first eligible harness).
- In `build_outputs`: Antigravity agent output, Pi fallback-skill output, and codex/antigravity command fallbacks are skipped (with a warning) when the harness is not active; the skills directory is written once, by the active harness.
- `awd-builder switch <h>` changes it and re-syncs with `--reset`.

### 6.4 Ownership and conflict safety (the manifest)

`.awd-builder/sync-manifest.json` = `{"version": 1, "files": {relative_path: sha256}}`.

- A destination is **overwritten** only if it is missing, already identical, or its current digest equals the recorded digest (i.e. the tool wrote it and nobody edited it).
- Otherwise it is a **conflict**; the whole sync aborts before writing anything unless `--force`.
- `--reset` deletes every manifest-tracked file first (after `_manifest_outputs` validates each path: relative, no `..`, no drive letters, not a directory, resolves inside the project), then regenerates.
- Sync never deletes stale outputs on a normal run; use `--reset`.
- `adopt_existing_files` records legacy files in the manifest after migration so they are treated as managed.

### 6.5 Agent overrides

`.awd-builder/overrides/<harness>/agents/<agent>.yaml` is read by `_agent_overrides` and merged over the generated frontmatter by `_merge_metadata` (override wins; `null` deletes a field). Validation:

- Keys must be simple identifiers; values must be YAML scalars/lists/maps (no recursion); `name` cannot be overridden.
- OpenCode: deprecated V1 fields rejected (`OPENCODE_DEPRECATED_AGENT_FIELDS`), only V2 fields allowed (`OPENCODE_AGENT_FIELDS`), `model` must be set in the plan instead.
- Codex: `developer_instructions` cannot be overridden; values are rendered via `_toml_value`.
- Antigravity: allowed fields, enums and types checked in `_validate_antigravity_overrides`.
- Overrides apply only to agents (and the Pi/fallback-skill path); commands and skills have none.

### 6.6 Canonical layout migration

`ensure_canonical_layout` runs at the start of every sync-like operation. If `.awd-builder/canonical` does not exist but any legacy `.agents/{agents,commands,skills}` does, it copies those into the new location (skipping `sync.exclude` matches and `awd-agent-*`/`awd-command-*` generated fallbacks) and adopts the legacy files into the manifest. It is a no-op once the canonical root exists.

### 6.7 `sync` / `switch` and plan type

`plan/loader.py` (`load_normalized_plan`) and `plan/model.py` (`detect_plan_kind`, `normalize_plan`) infer plan kind (`app` vs `workflow`) from plan content (falling back to the file name only for empty/ambiguous files), normalize aliases and legacy `tool`/`integration`/`model` fields, and accept `generator_model` alongside `model`. Before syncing, `ensure_plan_folders` creates any missing `folders` declared in the plan (or previews them on `--dry-run`).

---

## 7. Files that exist in a scaffolded project

```
<project>/
├── workflow-plan.yaml / app-workflow-plan.yaml     # user input (commit)
├── .awd-builder/
│   ├── canonical/{agents,commands,skills,scripts,gates}/  # source of truth (commit)
│   ├── overrides/<harness>/agents/<name>.yaml           # per-harness metadata (commit)
│   ├── canonical-manifest.json                          # canonical provenance (commit)
│   ├── external-skills-manifest.json                    # tool-owned external skill directories; gitignored
│   ├── sync-manifest.json                               # generated-output ownership; gitignored
│   ├── state.json                                       # active harness; gitignored
│   ├── runs/trace.jsonl                                 # run traces; gitignored
│   └── memory/memories.json                             # private memory; gitignored
├── evals/{routing.yaml, outcomes.yaml, results.json, results.md}  # evals
├── .claude/ .opencode/ .codex/ .cursor/ .github/{agents,prompts}/ .pi/ .agents/  # generated harness outputs; gitignored
└── <plan folders>/                                                # e.g. docs, scripts
```

Generator-native dirs (`.claude/skills`, ...) also hold third-party skills installed by `npx skills` and the `eval-creator` skill; these are **not canonical** and are only synced to other harnesses if copied into `.awd-builder/canonical/skills`.

---

## 8. Bundled assets

| Asset | Role | Consumed by |
| --- | --- | --- |
| `templates/workflow-plan.template.yaml` | Annotated sample plan (explicitly declares default `external_skills`) | `scaffold init` |
| `templates/presets/{operations,research,software}.yaml` | Domain preset workflow plans (explicitly declare default `external_skills`) | `scaffold init --template` |
| `templates/app-workflow-plan.template.yaml` | Sample app plan | `app init` |
| `skills/eval-creator/` | Custom builder skill registered in `CUSTOM_BUILDER_SKILLS`; prompts the generator to write `evals/routing.yaml` | copied to canonical skills by `scaffold`; read by `evals init` |
| `skills/workflow-memory/` | Consent-based memory protocol + v2 bundle export/import (`profile.json` + `memories.json`) | copied into canonical skills by `scaffold` |
| `skills/workflow-onboarding/` | SOP onboarding protocol populating `.awd-builder/memory/profile.json` | copied into canonical skills by `scaffold` (SOP workflows) |
| `skills/workflow-enhance/` | Built-in skill backing `/enhance` | copied into canonical skills by `scaffold` |
| `skills/workflow-trace/` | Built-in skill supporting run tracing | copied into canonical skills by `scaffold` |
| `commands/memory.md` | `/memory` command that fronts `workflow-memory` | copied into canonical commands by `scaffold` |
| `commands/onboard.md` | `/onboard` command that fronts `workflow-onboarding` | copied into canonical commands by `scaffold` (SOP workflows) |
| `commands/enhance.md` | `/enhance` command that fronts `workflow-enhance` | copied into canonical commands by `scaffold` |

Package data is declared in `pyproject.toml` (`[tool.setuptools.package-data]`); a new asset directory must be added there or it will not ship.

---

## 9. Setup and Tests

Set up a local editable environment:

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux:        source .venv/bin/activate
pip install -e ".[dev]"
python -m unittest discover -s tests
awd-builder --help
```

Run tests anytime with `python -m unittest discover -s tests` (the suite uses `unittest`; `pytest` is not required but can run them).

| Directory | Covers |
| --- | --- |
| `tests/cli/` | default paths, `evals` legacy rewrite, `--harness`, help snapshots, error handling, SOP/blueprint/multiformat/switch CLI tests |
| `tests/core/` | `HARNESS_SPECS`, `run_agent` / `run_codex_eval` command shapes, reporter, run trace logging |
| `tests/plan/` | plan kind detection, model normalization, validation edges, exclusions, SOP/blueprint validation |
| `tests/sync/` | output mapping, golden outputs & parity, manifest/conflicts, `--reset`, `external_skills` sync/uninstall/offline, overrides, capabilities, component loading |
| `tests/evals/` | routing inventory, exclusions, fallback-route normalization, isolation, results/summary, outcome & negative gate evals |
| `tests/scaffold/` | scaffold flow, guarded writes, `CUSTOM_BUILDER_SKILLS`, memory install, SOP interview & blueprint sync, scripts/gates & `scaffold runtime`, unified `enhance`, Spec Kit `app` |
| `tests/` root | `test_install_script.py`, `test_package_data.py`, `test_structure.py` |

External CLIs (`claude`, `codex`, `agy`, `opencode`, `npx`, `uv`, `specify`) are mocked; no test requires them.

---

## 10. Where to change things

| I want to... | Edit |
| --- | --- |
| Add a new output harness | `core/harnesses.py` (`HARNESS_SPECS` — `HARNESS_NAMES`, `WORKFLOW_HARNESS_NAMES`, `HARNESS_ALIASES`, `AGENTS_DIR_HARNESSES`, `HARNESS_CAPABILITIES`, `SPEC_KIT_INTEGRATIONS`, and `HARNESS_HINTS` are derived from it), `sync/outputs.py` (`_AGENT_WRITERS`, `_COMMAND_WRITERS`), plan templates, and golden/parity tests (`tests/sync/test_golden_outputs.py`, `tests/core/test_harnesses.py`) |
| Add a new custom builder skill | `core/constants.py` (`CUSTOM_BUILDER_SKILLS`), `resources/skills/<name>/`, and `pyproject.toml` package-data if needed |
| Add a new generator CLI | `core/constants.py` (`TOOLS`), `core/process.py` (`run_agent`), `plan/validation.py` model rules if needed |
| Make a new harness evaluable | `core/constants.py` (`EVAL_HARNESS_NAMES`), `core/process.py` (`run_agent`) |
| Change how canonical components are loaded | `sync/components.py` (`Component`, `load_canonical_components`), consumed by `sync/outputs.py`, `sync/overrides.py`, and `evals/components.py` |
| Add or normalize a plan field | `plan/model.py` (`Plan`, `normalize_plan`, `resolve_generator_model`), `plan/validation.py`, `plan/loader.py`, the templates, and README |
| Change CLI error handling or progress output | `cli/main.py` (central `WorkflowError`/`OSError` handler), `core/report.py` (`Reporter`, `get_reporter`, `use_reporter`) |
| Change what the generator is asked to write | `scaffold/prompts.py` (`build_prompt`, `MEMORY_AGENT_POLICY`), `scaffold/workflow.py` |
| Change routing eval prompts/format | `evals/cases.py` (`ROUTING_PROMPT`), `evals/workflows.py` (`EVAL_CREATION_PROMPT`), `resources/skills/eval-creator/SKILL.md` |
| Change memory behavior | `resources/skills/workflow-memory/SKILL.md`, `resources/commands/memory.md` (pure Markdown, no Python) |
| Bump the version | `src/awd_builder/__init__.py` only; then `python scripts/install.py` |
