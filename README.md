# awd-builder

Write one canonical agent workflow (agents, skills, and slash commands) and sync it to **OpenCode**, **Claude Code**, **Codex**, **Antigravity**, **GitHub Copilot**, **Pi**, and **Cursor** from a single YAML plan.

How it works:

1. **Plan**: Define your workflow in `workflow-plan.yaml`.
2. **Author**: `awd-builder` uses your chosen AI coding CLI (`claude`, `opencode`, `codex`, or `agy`) to draft canonical Markdown files under `.awd-builder/canonical/`.
3. **Sync**: Project those canonical files into the native formats of every harness you target.
4. **Test**: Run routing evals to verify each harness selects the right agent, skill, or command for a prompt.

---

## Prerequisites

- **Python 3.12** or newer
- **Node.js** (provides `npx`, used to install helper skills such as `skill-creator` and `command-creator`)
- At least one supported generator CLI on your `PATH` and signed in:
  - **Claude Code** (`claude`), **OpenCode** (`opencode`), **Codex** (`codex`), or **Antigravity** (`agy`)
- **uv** (optional — installed automatically if missing when using `awd-builder app` for Spec Kit projects)

---

## Installation

Install with [pipx](https://pipx.pypa.io) (recommended):

```bash
pipx install git+https://github.com/rjasino/awd-builder.git
```

Or with [uv](https://docs.astral.sh/uv/):

```bash
uv tool install git+https://github.com/rjasino/awd-builder.git
```

To pin a specific release tag:

```bash
pipx install git+https://github.com/rjasino/awd-builder.git@v0.6.1
```

Upgrade an existing installation with:

```bash
pipx upgrade awd-builder
```

---

## Quick start

1. **Extract an SOP blueprint or start from a template** in your project folder (defaults to the current directory):

   ```bash
   awd-builder scaffold interview --sop-file docs/sop.pdf --sop-file docs/flow.png
   ```

   This writes a domain-only `blueprint.yaml` (leaving your SOP files strictly read-only). Answer any `open_questions` during interactive review (stored in `blueprint.yaml` under `sop.clarifications`), set `sop.blueprint_approved: true` (or pass `--approve`), and run `awd-builder blueprint sync` whenever your SOP documents change.

   Next, synthesize `workflow-plan.yaml` from the approved blueprint (or start directly from a `--template` preset: `general`, `operations`, `research`, or `software` when no `blueprint.yaml` exists):

   ```bash
   awd-builder scaffold init
   ```

   Open `workflow-plan.yaml`, set `generator` (the CLI that authors your files), list your target `harnesses`, and review the generated `agents`, `skills`, and `commands`. Manual component authoring remains fully supported without a `blueprint.yaml`.

2. **Preview, then scaffold**:

   ```bash
   awd-builder scaffold run --dry-run
   awd-builder scaffold run
   ```

   `--dry-run` prints the prompts without spending tokens or writing files. When you run without `--dry-run`, `awd-builder` creates your canonical files in `.awd-builder/canonical/` and syncs them to every selected harness.

3. **Edit and re-sync**:

   Edit files under `.awd-builder/canonical/` directly, or use `awd-builder enhance` (or `/enhance` inside a harness) to apply non-destructive changes across your SOP/blueprint, `workflow-plan.yaml`, or canonical files, then sync changes to all harnesses:

   ```bash
   awd-builder sync
   ```

4. **Generate and run routing evals**:

   ```bash
   awd-builder evals init
   awd-builder evals run --harness claude-code
   ```

   This creates test cases in `evals/routing.yaml`, tests whether the selected harness routes prompts to the right component, and writes reports to `evals/results.json` and `evals/results.md`.

---

## User guide

### 1. Configuring `workflow-plan.yaml`

Run `awd-builder scaffold init [project]` to generate an annotated `workflow-plan.yaml`.

#### Generator vs. harnesses

- **`generator`**: The CLI used to author canonical files, run `enhance`, generate evals, and diagnose eval failures. Supported values: `claude-code`, `opencode`, `codex`, `antigravity` (`agy`).
- **`harnesses`**: One or more output targets to sync your workflow to. Supported values: `opencode`, `claude-code`, `codex`, `github-copilot`, `pi`, `cursor`, `antigravity`.
- **`default_harness`** _(optional)_: Which harness owns the shared `.agents/` directory initially when multiple `.agents/`-based harnesses are targeted.

> Existing plans using the older `tool` field remain valid and map that tool as both `generator` and single output harness.

#### Models

The top-level `model` field configures the **generator** only (for scaffolding, `enhance`, `evals init`, and failure diagnosis). Omit it to use the generator's default model.

| `generator`   | Top-level `model` format                                                                                                                |
| ------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| `claude-code` | Model name or alias accepted by Claude Code (for example, `sonnet`)                                                                     |
| `opencode`    | `provider/model`, optionally with `#variant` (for example, `opencode-go/claude-haiku-5-5#high`). Run `opencode models` to list options. |
| `codex`       | Model identifier accepted by the Codex CLI                                                                                              |
| `antigravity` | Model listed by `agy models`                                                                                                            |

The top-level `model` is **not** copied into generated agents. To set a model for a specific agent, add `model` under that agent in `agents:`:

- For **OpenCode**, use `provider/model` (with optional `#variant`).
- For **Antigravity**, use `inherit`, `flash`, or `pro`.
- If targeting multiple harnesses, choose a value accepted by all of them or omit the per-agent `model` to use each harness's default.

#### Excluding components from sync (`sync.exclude`)

To keep draft or third-party components out of synced harness outputs, add canonical routes or `*` / `?` wildcard patterns under `sync.exclude` (`skill/eval-creator` and configured `external_skills` are already excluded by default, while `workflow-memory`, `/memory`, `workflow-enhance`, and `/enhance` remain included):

```yaml
sync:
  exclude:
    - skill/speckit-*
    - agent/draft-*
    - command/internal
```

If you add an already-synced component to `sync.exclude` later, run `awd-builder sync --reset` to remove its previously synced target files. `awd-builder sync` also ensures any missing `folders` declared in `workflow-plan.yaml` exist (or previews them with `--dry-run`).

#### Customizing helper skills (`external_skills`)

Workflow plan templates explicitly declare `skill-creator` and `command-creator` under `external_skills`. Both `scaffold run` and `sync` install missing declared external skills via `npx skills add` across all configured harness skill directories (plus the generator's skill directory if it differs), deduplicating shared directories so each missing skill is fetched at most once.

```yaml
external_skills:
  - repo: anthropics/skills
    skill: skill-creator
  - repo: softaworks/agent-toolkit
    skill: command-creator
```

- **Omitting `external_skills`** keeps backward compatibility and falls back to the built-in defaults (`skill-creator` and `command-creator`).
- **Setting `external_skills: []`** disables installation and uninstalls previously tool-tracked external skills on the next `sync`.
- **Safe uninstall**: Tool-installed external skill paths are tracked in `.awd-builder/external-skills-manifest.json` (separate from `sync-manifest.json`). Removing an entry from `external_skills`, adding it to `sync.exclude`, or removing a harness deletes only tool-tracked copies and leaves unmanaged directories untouched.
- **Offline behavior**: `sync` warns and continues syncing canonical files if `npx` is unavailable or a download fails, while `scaffold run` fails with an actionable error because helper skills are required for scaffolding.

#### Passing arguments to commands

Include `$ARGUMENTS` in a command's `instructions` to forward everything the user types after the slash command:

```yaml
commands:
  - name: review
    description: Review files for bugs and missing tests.
    instructions: |
      Review $ARGUMENTS for bugs and missing tests.
```

Running `/review src/auth.ts` passes `src/auth.ts` as `$ARGUMENTS`. OpenCode commands also support positional placeholders like `$1` and `$2`. Because argument expansion is handled by each target harness (and fallback formats may differ), review generated command files when targeting harnesses that use prompt or skill fallbacks.

---

### 2. Editing, enhancing, and syncing canonical files

Canonical source files live under:

- `.awd-builder/canonical/agents/`
- `.awd-builder/canonical/skills/`
- `.awd-builder/canonical/commands/`
- `.awd-builder/canonical/scripts/`
- `.awd-builder/canonical/gates/`

Re-running `awd-builder scaffold run` is safe: it only generates missing components and leaves existing canonical files untouched (preserving manual edits tracked in `.awd-builder/canonical-manifest.json`). To regenerate a component from scratch, delete its canonical file and re-run `scaffold run`.

#### Where to make changes after testing

| What you want to change | Where to edit / command | Next step |
| --- | --- | --- |
| Prompts, instructions, skill content, scripts, or gates | `.awd-builder/canonical/` (or `awd-builder enhance --scope component` / `/enhance`) | `awd-builder sync` (automatic with `enhance`) |
| Add, remove, or rewire agents, skills, commands, scripts, or gates | `workflow-plan.yaml` (or `awd-builder enhance --scope plan` / `/enhance`) | `awd-builder scaffold run` + `sync` (automatic with `enhance`) |
| Underlying SOP steps, business rules, approvals, or exceptions | Source SOP files / `blueprint.yaml` (or `awd-builder enhance --scope process` / `/enhance`) | `awd-builder blueprint sync` (automatic with `enhance`) |

Avoid editing generated files inside harness folders (`.claude/`, `.opencode/`, `.agents/`, etc.) directly—those are overwritten or flagged as conflicts by `sync`.

#### Enhancing a workflow (`awd-builder enhance` and `/enhance`)

`awd-builder enhance` is the single, non-destructive entry point for updating an existing workflow across any layer. You can also invoke `/enhance <request>` inside any synced harness (backed by the built-in `workflow-enhance` skill):

- **`--scope auto`** (default): Classifies your request into `process`, `plan`, or `component` and shows a diff/target list for confirmation before writing (pass `--approve` or `--yes` to skip prompts).
- **`--scope process`**: Incrementally updates `blueprint.yaml` (optionally ingesting `--sop-file` inputs), patches only the affected entries in `workflow-plan.yaml`, patches only affected canonical files, and syncs harnesses.
- **`--scope plan`**: Incrementally updates `workflow-plan.yaml` (agents, skills, commands, scripts, gates), reconciles only added or modified canonical files, and syncs harnesses.
- **`--scope component`**: Patches one or more canonical files under `.awd-builder/canonical/{agents,skills,commands,scripts,gates}` and syncs harnesses.

```bash
# Auto-classify an inline request and confirm diffs interactively
awd-builder enhance --request "Add a security-check gate before deploy"

# Process/SOP change with an updated SOP file (non-interactive)
awd-builder enhance --scope process --sop-file docs/sop.md --request "Require manager approval over $500" --approve

# Update a single canonical file directly from a Markdown plan (agents, skills, commands, scripts, or gates)
awd-builder enhance --file .awd-builder/canonical/agents/planner.md --instructions docs/plan.md
```

Non-destructive protections:
- **Unaffected files untouched**: `workflow-plan.yaml` and canonical files not impacted by the change are preserved verbatim; modified generated files are patched in-place.
- **Customization protection**: Canonical files marked `customized` or `manual` in `.awd-builder/canonical-manifest.json` are preserved with a warning unless `--force` is passed (or `--file` targets them explicitly).
- **Safe removals**: Components removed from `workflow-plan.yaml` are kept on disk with a warning unless `--prune` is passed.
- **Dry run**: Use `--dry-run` to preview classification and prompts without calling the generator or modifying files.

> The built-in skill names `workflow-memory` and `workflow-enhance` and command names `memory` and `enhance` are reserved.

#### Syncing and conflict protection

Run `awd-builder sync` after editing canonical files or `workflow-plan.yaml`. For workflow plans, `sync` also installs missing `external_skills` and removes previously tracked copies that were removed from the plan or excluded.

`awd-builder` tracks generated outputs in `.awd-builder/sync-manifest.json` (and tool-installed external skills in `.awd-builder/external-skills-manifest.json`). If you manually edited a generated harness file (or an untracked file exists at the destination), `sync` stops rather than overwriting your changes.

- Review the conflict, then use `awd-builder sync --force` if you want to overwrite local changes.
- To clean up stale outputs (for example, after removing a component or harness from `workflow-plan.yaml`) and rebuild cleanly, preview and run a reset:

  ```bash
  awd-builder sync --reset --dry-run
  awd-builder sync --reset
  ```

  `--reset` removes files recorded in `sync-manifest.json` and regenerates them, while preserving `.awd-builder/canonical/`, overrides, memory, and untracked files.

#### Switching the active `.agents/` harness

OpenCode, Codex, Antigravity, GitHub Copilot, and Pi all read from the shared `.agents/` directory. Because some of them write different formats into `.agents/` (for example, Antigravity agents vs. fallback skills), only one harness owns `.agents/` at a time.

Switch which harness owns `.agents/` and re-sync with:

```bash
awd-builder switch codex
```

---

### 3. Per-harness agent overrides

Keep harness-specific agent metadata in override files instead of editing generated harness files directly. Create a starter override file with:

```bash
awd-builder overrides --harness opencode --agent planner
```

This creates `.awd-builder/overrides/opencode/agents/planner.yaml` (without overwriting existing files). For example, an OpenCode override:

```yaml
mode: primary
permissions:
  - action: edit
    resource: "*"
    effect: deny
steps: 8
```

During `sync`:

- Override fields take precedence over generated metadata; set a field to `null` to remove it.
- The canonical agent name and instruction body remain controlled by `.awd-builder/canonical/agents/<agent>.md`.
- **OpenCode** uses V2 fields (set `model` in `workflow-plan.yaml` under `agents:`, not in overrides).
- **Codex** emits overrides as TOML fields (`developer_instructions` cannot be overridden).
- **Antigravity** (`--harness antigravity` or `--harness agy`) supports `mainAgent`, `subagent`, `model`, `commandExecutionPolicy`, `tools`, `skills`, `plugins`, and `mcpServers`.

---

### 4. Built-in onboarding, structured profile, and project memory

Scaffolded workflows use a **3-layer context model**:

1. **Shared domain context (committed):** `.awd-builder/canonical/` (including `onboarding.yaml` on SOP workflows, generated from `sop.onboarding` in `blueprint.yaml`).
2. **Structured local profile (gitignored):** `.awd-builder/memory/profile.json`, populated by `/onboard` on SOP workflows. Holds baseline user/environment context and onboarding completion state.
3. **Learned / episodic memory (gitignored):** `.awd-builder/memory/memories.json`, holding ongoing consent-based preferences, decisions, conventions, and facts (with optional `category` and `source` fields).

On **SOP workflows**, `sop.onboarding.required: true` (the default) makes onboarding required before using agents or commands: `sync` injects a `require-onboarding` pre-execution check into rendered agents and commands (exempting `/onboard` and `/memory` so you can onboard or import your saved profile first). Set `sop.onboarding.required: false` for optional onboarding (all onboarding files stay installed, but no blocking gate is injected):

- `/onboard` (`start`, `status`, `update`, `reset`) — completes or updates `.awd-builder/memory/profile.json`. When `sop.onboarding.schema_version` increases, `/onboard update` prompts only for newly added or missing required fields while preserving existing answers.

Manage local profile and learned memories directly in your coding agent with:

- `/memory remember`
- `/memory recall`
- `/memory forget`
- `/memory compact`
- `/memory export` — writes a portable **v2 JSON bundle** containing both `profile.json` and `memories.json`.
- `/memory import` — validates and restores a v1 (`memories` only) or v2 (`profile` + `memories`) bundle.

> The built-in skill names `workflow-memory`, `workflow-enhance`, and `workflow-onboarding` and command names `memory`, `enhance`, and `onboard` are reserved.

---

### 5. Routing evals

Routing evals test whether a target harness routes user prompts to the expected `agent/<name>`, `skill/<name>`, `command/<name>`, or `none`.

1. **Generate eval cases** from your current canonical components:

   ```bash
   awd-builder evals init
   ```

   This writes `evals/routing.yaml` (the frozen set). If `evals/routing.yaml` already exists, `evals init` writes proposed cases to `evals/fresh.yaml` by default so approved cases are never overwritten. Use `--append` to add new `status: proposed` cases to `evals/routing.yaml`, `--dry-run` to preview the prompt, or `--force` to replace it.

   Routing cases support optional contract fields (`route`, `type`: `positive` / `paraphrase` / `near-miss` / `none`, `critical`, `expect` alias for `expected`, `must_not`, and `status`).

   To exclude additional non-workflow components from eval generation and runs (`skill/eval-creator` and configured `external_skills` are excluded by default), add them to `workflow-plan.yaml`:

   ```yaml
   evals:
     exclude:
       - skill/speckit-*
       - skill/awd-*
   ```

2. **Run routing evals** against one or more supported eval harnesses (`opencode`, `claude-code`, `codex`, or `antigravity`):

   ```bash
   awd-builder evals run --harness codex
   awd-builder evals run --harness opencode --harness claude-code --trials 3
   awd-builder evals run --all-harnesses --trials 3
   ```

   Results are stored separately per harness under `evals/results/<harness>.json` and `evals/results/<harness>.md` (with `.holdout` / `.fresh` / `.outcomes` suffixes for other sets) so running one harness never overwrites another.

   Useful options:
   - `--set {frozen,holdout,fresh}`: select the eval set (`fresh` reports advisory findings without failing the gate; `holdout` suppresses automatic failure analysis to avoid overfitting)
   - `--trials <N>`: run each case `N` times in isolated environments and report pass rates
   - `--threshold <PCT>` / `--critical-threshold <PCT>`: pass-rate gate thresholds (defaults: `90` / `100`)
   - `--only <id>`: run a single eval case
   - `--model <MODEL>`: override the evaluated harness model (single harness only)
   - `--no-analysis`: skip automatic failure diagnosis
   - `--output <path>` / `--summary <path>`: override default report paths (single harness only)
   - `--dry-run`: preview prompts without calling the harness CLI

   `--model` selects the model used by the evaluated harness; it is separate from the top-level generator `model` configured for workflow generation. It applies to routing evals and model-backed outcome cases, including approval gates; deterministic script cases do not call a model. Trace tool/skill calls are preferred over self-reported `ROUTE:` lines when present in harness output.

3. **Compare harnesses & promote exploratory cases**:

   ```bash
   awd-builder evals compare
   awd-builder evals promote <case-id> --dry-run
   awd-builder evals promote <case-id>
   ```

4. **Re-analyze saved failures**:

   ```bash
   awd-builder evals diagnose --harness codex
   ```

4. **Run outcome and negative gate evals** (`evals/outcomes.yaml`):

   Define deterministic `script`, negative `gate` (`blocked: true`), and `outcome` (`must_include` / `must_not_include`) cases in `evals/outcomes.yaml`, then run:

   ```bash
   awd-builder evals run --harness codex --suite outcomes
   awd-builder evals run --harness codex --suite outcomes --model gpt-4.1
   awd-builder evals run --harness codex --suite all
   ```

---

### 6. Application projects (Spec Kit)

For building an application with [GitHub Spec Kit](https://github.com/github/spec-kit) rather than a standalone agent workflow:

1. **Create an app plan**:

   ```bash
   awd-builder app init
   ```

   Edit `app-workflow-plan.yaml` to set `harnesses` (`opencode`, `claude-code`, `codex`, `github-copilot`, `pi`, `cursor`), `folders`, and Spec Kit `extensions` (`assess`, `bug`).

2. **Preview, then scaffold**:

   ```bash
   awd-builder app run --dry-run
   awd-builder app run
   ```

   `app run` installs `uv` if missing, installs or upgrades `specify-cli`, initializes Spec Kit for all selected integrations, and registers the requested extensions. To re-sync canonical skills for an app project later, run:

   ```bash
   awd-builder sync --plan app-workflow-plan.yaml
   ```

---

### 7. Deterministic scripts and gates

For rules that must **never** vary (eligibility checks, payment verification, schema validation) or actions requiring **human approval**, define `scripts:` and `gates:` in `workflow-plan.yaml`:

```yaml
script_runtime: shell   # optional plan-wide default: python | node | shell (default: shell)

scripts:
  - name: check-payment
    description: Verify order payment status before fulfillment.
    runtime: python     # optional per-script override: python | node | shell
    input_schema:
      type: object
      required: [order_id]
    output_schema:
      type: object
      required: [paid]

gates:
  - name: require-paid-order
    kind: script
    script: check-payment
    applies_to: [agent/fulfillment, command/ship]
    when: before
    on_fail: block
```

`scaffold run` creates starter scripts under `.awd-builder/canonical/scripts/<name>/` (`spec.yaml` and `run.sh` / `run.py` / `run.js`) and gate definitions under `.awd-builder/canonical/gates/<name>.yaml`. A script's runtime resolves as: its own `runtime`, else the plan's `script_runtime`, else `shell`.

**How scripts and gates are integrated and triggered:**

- `sync` does **not** copy `scripts/` or `gates/` folders into harness directories (`.claude/`, `.opencode/`, `.agents/`, etc.).
- Instead, `sync` matches each gate's `applies_to` patterns against `agent/<name>` and `command/<name>` routes (gates targeting `skill/<name>` are not injected) and appends a `## Mandatory Gates` section directly into the rendered agent/command files (or `awd-agent-*` / `awd-command-*` skill fallbacks).
- At runtime, the agent or command triggers the script in `.awd-builder/canonical/scripts/<name>/` with JSON on `stdin` (or requests explicit user approval for `approval` gates) according to the `when` (`before` / `after`) and `on_fail` (`block` / `escalate`) rules.
- Harnesses that rely on prompt-level enforcement rather than native hooks surface a warning during `sync`.
- To switch the script runtime on an already-scaffolded workflow without touching agents, skills, or commands, run `awd-builder scaffold runtime --runtime <python|shell|node>` (or target one script with `--script <name>`).

---

## Command reference

`[p]` is an optional project path (defaults to the current directory). Run any command with `--help` for all options.

| Command                                                      | Purpose                                                                                                     |
| ------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------- |
| `awd-builder scaffold interview [p]`                         | Extract an SOP blueprint (`blueprint.yaml`) from Q&A or read-only `--sop-file` sources                      |
| `awd-builder blueprint sync [p]`                             | Detect SOP source drift and reconcile `blueprint.yaml` without modifying SOP files or `workflow-plan.yaml` |
| `awd-builder scaffold init [p]`                              | Synthesize `workflow-plan.yaml` from `blueprint.yaml`, or write a starter `--template` preset               |
| `awd-builder scaffold run [p]`                               | Generate missing canonical files and sync selected harnesses                                                |
| `awd-builder scaffold runtime [p]`                           | Change script runtime (`python`, `shell`, or `node`) on an already-scaffolded workflow                      |
| `awd-builder enhance [p] [--request TEXT \| --instructions PLAN.md]` | Non-destructively enhance across `process`, `plan`, or `component` scope (`--file`, `--scope`, `--force`, `--prune`), then sync |
| `awd-builder sync [p]`                                       | Sync `.awd-builder/canonical/` components to selected harnesses                                             |
| `awd-builder sync [p] --reset`                               | Remove manifest-tracked outputs, then rebuild them                                                          |
| `awd-builder switch <harness> [p]`                           | Switch the active `.agents/` harness and re-sync                                                            |
| `awd-builder overrides --harness H --agent A [p]`            | Create a starter per-harness agent override YAML                                                            |
| `awd-builder evals init [p]`                                 | Generate routing eval cases without overwriting approved frozen cases                                       |
| `awd-builder evals run [p] --harness H`                      | Run routing evals (repeatable `--harness` or `--all-harnesses`, `--trials`, `--set`) and save per-harness reports |
| `awd-builder evals compare [p]`                              | Compare saved per-harness routing eval results in a route × harness × model matrix                          |
| `awd-builder evals promote [p] <id>...`                      | Promote reviewed cases from `evals/fresh.yaml` into `evals/routing.yaml`                                    |
| `awd-builder evals diagnose [p] [--harness H]`               | Re-analyze failed cases from saved eval results                                                             |
| `awd-builder runs log [p] --route R --status S`              | Append a structured run event to `.awd-builder/runs/trace.jsonl`                                            |
| `awd-builder runs summary [p]`                               | Summarize workflow run history (`--json` supported)                                                         |
| `awd-builder app init [p]`                                   | Write an `app-workflow-plan.yaml` template into a project                                                   |
| `awd-builder app run [p]`                                    | Scaffold a Spec Kit application for selected harnesses                                                      |

---

## Output locations

### Project layout

```text
<project>/
├── workflow-plan.yaml                 # Your workflow plan (or app-workflow-plan.yaml)
├── .awd-builder/
│   ├── canonical/{agents,skills,commands,scripts,gates}/  # Canonical source of truth (edit & commit)
│   ├── overrides/<harness>/agents/    # Per-harness agent metadata overrides (commit)
│   ├── canonical-manifest.json        # Tracks canonical file provenance (commit)
│   ├── external-skills-manifest.json  # Tracks tool-installed external skill directories (gitignored)
│   ├── sync-manifest.json             # Tracks generated files for conflict detection (gitignored)
│   ├── state.json                     # Active .agents/ harness (gitignored)
│   ├── runs/trace.jsonl               # Workflow run traces (gitignored)
│   └── memory/memories.json           # Private project memory (gitignored)
├── evals/                             # routing.yaml, outcomes.yaml, results.json, results.md
└── .claude/ .opencode/ .codex/ .cursor/ .github/{agents,prompts}/ .pi/ .agents/  # Synced harness outputs (gitignored)
```

> **Note:** Only `.github/agents/` and `.github/prompts/` are ignored—the rest of `.github/` (such as CI workflows) stays tracked. Teammates should run `awd-builder sync` after cloning or pulling to recreate local harness outputs.

### Per-harness output mapping

| Harness            | Agents                                | Skills            | Commands                                |
| ------------------ | ------------------------------------- | ----------------- | --------------------------------------- |
| **OpenCode**       | `.opencode/agents/`                   | `.agents/skills/` | `.opencode/commands/`                   |
| **Claude Code**    | `.claude/agents/`                     | `.claude/skills/` | `.claude/commands/`                     |
| **Codex**          | `.codex/agents/` (TOML)               | `.agents/skills/` | `.agents/skills/awd-command-*` fallback |
| **Antigravity**    | `.agents/agents/`                     | `.agents/skills/` | `.agents/skills/awd-command-*` fallback |
| **GitHub Copilot** | `.github/agents/`                     | `.agents/skills/` | `.github/prompts/`                      |
| **Pi**             | `.agents/skills/awd-agent-*` fallback | `.agents/skills/` | `.pi/prompts/`                          |
| **Cursor**         | `.cursor/agents/`                     | `.cursor/skills/` | `.cursor/commands/`                     |

---

## Contributing

For repository layout, architecture, dependency rules, and testing instructions, see [`docs/architecture.md`](docs/architecture.md).

### Test the checkout in a temporary environment (Windows PowerShell)

To try the current checkout without changing a globally installed `awd-builder`, create a virtual environment outside the repository. Run these commands from the repository root and use a disposable test project; a normal scaffold run can invoke external installers and agent generators.

```powershell
$testRoot = Join-Path $env:TEMP "awd-builder-test-$(Get-Date -Format yyyyMMdd-HHmmss)"
py -3.13 -m venv "$testRoot\venv"
& "$testRoot\venv\Scripts\python.exe" -m pip install -e .
& "$testRoot\venv\Scripts\awd-builder.exe" --version
& "$testRoot\venv\Scripts\awd-builder.exe" scaffold run "C:\path\to\test-project" --dry-run
```

After reviewing the dry run, omit `--dry-run` to scaffold the test project. Change `3.13` to an installed Python version `3.12` or newer (or use `python -m venv "$testRoot\venv"`) if needed. This environment uses the current source checkout and does not replace the global CLI. Removing it does **not** undo files written to the test project.

When finished, remove only the temporary environment:

```powershell
Remove-Item -Recurse -Force "$testRoot"
```

Local testing does not require a Git tag or push. Tag and push only when you intend to publish the tested code.
