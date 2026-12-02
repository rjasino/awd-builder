# awd-builder

Scaffold one canonical agent workflow and sync it to OpenCode, Claude Code, Codex, GitHub Copilot, Pi, and Cursor from a YAML plan.

## Prerequisites

- Python 3.9 or newer
- Node.js (provides `npx`, used to install `skill-creator` and `command-creator`)
- Claude Code (`claude`) or OpenCode (`opencode`) on your PATH and signed in as the authoring generator
- Codex CLI (`codex`) on your PATH and signed in when Codex is selected as an eval harness

## Install

Recommended, with [pipx](https://pipx.pypa.io):

```
pipx install git+https://github.com/rjasino/awd-builder.git
```

With uv:

```
uv tool install git+https://github.com/rjasino/awd-builder.git
```

Pin a release tag:

```
pipx install git+https://github.com/rjasino/awd-builder.git@v0.1.0
```

Upgrade later with `pipx upgrade awd-builder`.

From a clone of this repo, `scripts/install.py` installs or upgrades to the version in `src/awd_builder/__init__.py`. It does nothing when that version is already installed, so it is safe to run again after each version bump:

```
python scripts/install.py
```

## Quick start

1. Create a plan in your project. The current folder is the default; optionally pass a project path:

   ```
   awd-builder scaffold init
   ```

   Edit `<project>/workflow-plan.yaml`. Set `generator` to `claude-code`, `opencode`, `codex`, or `antigravity` (the latter runs the `agy` CLI), choose one or more output `harnesses`, and list the folders, agents, skills, and commands you want. Supported workflow harnesses are `opencode`, `claude-code`, `codex`, `github-copilot`, `pi`, `cursor`, and `antigravity`. Existing plans using the old `tool` field remain valid and map that tool as both generator and single output harness.

   The top-level `model` is selected for the **generator**, not by the output `harnesses`. It is used for scaffolding, canonical-file enhancement, eval generation, and failure diagnosis; leave it out to use the generator's configured default.

   | `generator` | Model value |
   | --- | --- |
   | `claude-code` | A model name or alias accepted by Claude Code, such as `sonnet`. |
   | `opencode` | `provider/model`, optionally with `#variant` (for example, `opencode-go/claude-haiku-5-5#high`). Run `opencode models` to see available models. |
   | `codex` | A model identifier accepted by the Codex CLI and your account configuration. |
   | `antigravity` | A model listed by `agy models`. |

   This top-level setting is **not copied into generated agents**. To set an agent's model, add `model` to that agent under `agents`; the value must match the target harness format. For OpenCode, use `provider/model` with an optional `#variant`; for Antigravity, use `inherit`, `flash`, or `pro`. If targeting multiple harnesses, choose a value accepted by all of them or omit the agent-level setting to use each harness's default.

   Routing evals are separate: `awd-builder evals run --harness <name>` uses the explicitly selected harness's configured model, not the top-level generator model.

   When OpenCode is the generator, `awd-builder` explicitly runs its built-in `build` agent for scaffolding, canonical enhancement, eval generation, and diagnosis. Codex authoring runs with workspace-write sandboxing; routing evaluations use a read-only sandbox. Antigravity authoring uses `agy -p`; its native agents and skills are discovered directly from `.agents/`. Routing tests run against the harness explicitly passed with `--harness`, using that harness's configured agent/model.

2. Preview, then scaffold:

   ```
   awd-builder scaffold run <project> --dry-run
   awd-builder scaffold run <project>
   ```

   The scaffold creates canonical agents, skills, and commands under `.agents/`, asks the selected generator to author missing components, then syncs them to each selected harness. It also installs the generator helpers `skill-creator` and `command-creator` with `npx skills`. Skills use the Agent Skills format in `.agents/skills`; Claude Code and Cursor receive native skill copies because they do not discover that shared directory. Antigravity reads canonical agents and skills directly; commands are exported as `awd-command-*` skills, with a warning to review `$ARGUMENTS` usage. Each authoring call costs tokens, so use `--dry-run` first.

   Canonical source files live in `.agents/agents`, `.agents/skills`, and `.agents/commands`. Use `awd-builder sync` to re-sync after editing canonical files; the project path is optional and defaults to the current directory. Synced outputs are tracked in `.awd-builder/sync-manifest.json`; conflicts with untracked or locally modified target files stop the sync. Review before using `awd-builder sync --force`, which overwrites those files. Sync does not delete stale outputs when a component or harness is removed from the plan.

   To discard prior synced copies and rebuild from the current canonical workflow, preview with `awd-builder sync --reset --dry-run`, then run `awd-builder sync --reset`. Reset removes files recorded in the sync manifest (including local edits to those generated files), but leaves canonical `.agents/` files, overrides, memory, and untracked harness settings in place. Untracked files that collide with current outputs still block the reset unless `--force` is supplied.

   To exclude canonical components from syncing to harnesses (such as third-party or draft skills), configure a denylist under `sync.exclude` in `workflow-plan.yaml` using canonical routes or `*` / `?` wildcard patterns:

   ```yaml
   sync:
     exclude:
       - skill/speckit-*
       - agent/draft-*
       - command/internal
   ```

   `sync.exclude` is respected by `sync`, `scaffold run`, `enhance`, `switch`, and `app run`, and also controls which legacy `.agents/` components are excluded when migrating to `.awd-builder/canonical/`. Third-party skills, agents, and commands matching `sync.exclude` are left untouched outside `.awd-builder/canonical/` so they can be managed independently of `awd-builder`. If a previously synced component is later added to `sync.exclude`, run `awd-builder sync --reset` to remove its previously synced target files.

   To customize or disable the third-party skills installed via `npx skills add` during `scaffold run` (by default `skill-creator` and `command-creator`), set `external_skills` in `workflow-plan.yaml` (or `external_skills: []` to skip them; any skill listed in `sync.exclude` is also skipped):

   ```yaml
   external_skills:
     - repo: anthropics/skills
       skill: skill-creator
   ```

   To enhance one canonical file using a Markdown plan, run:

   ```
   awd-builder enhance --file .agents/agents/planner.md --instructions docs/plan.md
   ```

   The project path is optional and defaults to the current directory. The command uses the generator and model from `workflow-plan.yaml`, asks it to update the selected canonical file, then syncs the configured harnesses. Use `--dry-run` to preview the prompt without calling the generator or syncing. If a generated harness file has local edits, sync retains its conflict protection and may stop after the canonical file has been updated.

   From the project folder, generate a starter override with `awd-builder overrides --harness opencode --agent planner`. This creates `.awd-builder/overrides/opencode/agents/planner.yaml` without overwriting an existing file. Keep harness-specific agent metadata in these override files rather than editing generated agent files. For example, an OpenCode override can contain:

   ```yaml
   mode: primary
   permissions:
     - action: edit
       resource: "*"
       effect: deny
   steps: 8
   ```

   Sync merges these fields into the generated agent metadata; override values take precedence over generated metadata, and a `null` value removes a generated field. The canonical agent name and instruction body remain controlled by `.awd-builder/canonical/agents/<agent-name>.md`. OpenCode overrides use V2 fields; set an agent's model under `agents` in the plan rather than in an OpenCode override. For Codex, overrides are emitted as TOML fields, and `developer_instructions` cannot be overridden. For Google Antigravity, use `--harness antigravity` (or `--harness agy`) to create `.awd-builder/overrides/antigravity/agents/<agent-name>.yaml` with supported fields (`mainAgent`, `subagent`, `model`, `commandExecutionPolicy`, `tools`, `skills`, `plugins`, `mcpServers`).

   The generated workflow has private, project-local memory at `.awd-builder/memory/memories.json`; this store is gitignored. Generated agents are instructed to recall relevant memories and ask before saving useful new information. Use `/memory remember`, `/memory recall`, `/memory forget`, `/memory compact`, `/memory export`, or `/memory import` to manage it. The built-in skill/command names `workflow-memory` and `memory` are reserved.

   Re-running `scaffold run` is safe: it creates missing canonical components and syncs target copies. Existing generated files are not regenerated. Edit the canonical file or remove it to change/regenerate a component.

3. Generate routing eval cases with the project's configured generator:

   ```
   awd-builder evals init
   ```

   This uses the `eval-creator` skill in an isolated temporary workspace to write `evals/routing.yaml` from the current canonical files in `.agents/`, so direct edits to agents, skills, or commands are reflected without updating the component list in `workflow-plan.yaml`. To omit non-workflow components, list their canonical routes (or `*` / `?` wildcard patterns) under `evals.exclude` in `workflow-plan.yaml`:

   ```yaml
   evals:
     exclude:
       - skill/spec-kit
       - skill/speckit-*
       - skill/awd-*
       - skill/eval-creator
   ```

   Exclusions apply to generated cases, route validation, and runtime routing. When exclusions are configured, evals run in a temporary copy containing only the included canonical components, so the selected harness cannot discover excluded workspace skills there. Harness-native workflow outputs are regenerated in that copy, but project-specific harness settings are not copied; the CLI's user-level settings apply. If you change exclusions after generating cases, rerun `awd-builder evals init --force` or edit `evals/routing.yaml`; cases targeting excluded routes will fail validation. For eval generation, only canonical workflow context is copied; project harness configs and generated workflow agents are excluded. The validated file is copied back, and the temporary workspace is deleted. The plan still provides workflow metadata and generator settings. Use `--dry-run` to preview the prompt or `--force` to replace an existing eval file. Review and edit the generated cases as needed.

4. Run the routing evals against the harness you want to test:

   For example, if Codex is selected in `workflow-plan.yaml`:

   ```
   awd-builder evals run --harness codex
   ```

   `--harness` is required; choose a harness listed in `workflow-plan.yaml`. Supported eval runtimes are OpenCode, Claude Code, Codex, and Antigravity (`agy`). The generator remains the authoring CLI used by `evals init` and failure analysis; it does not select the eval runtime. Before a real run, `awd-builder` checks that the selected harness CLI is on `PATH`; dry-runs do not require it. This check confirms the executable is present, not that it is authenticated or trusted. OpenCode uses the project's configured default agent, not `build`; Codex runs non-interactively in a read-only sandbox; Antigravity runs in plan mode and reads its JSON response. Codex and Antigravity command fallbacks such as `awd-command-review` are treated as aliases for their canonical `command/review` route, not as separate skills. Older eval cases that expect generated fallback IDs are normalized to canonical routes when loaded; rerun `awd-builder evals init --force` to refresh the file itself. Each run saves a JSON report to `evals/results.json` and a Markdown summary to `evals/results.md`. The JSON includes per-case expected and actual routes, pass status, agent output, and a snapshot of canonical component IDs, descriptions, paths, and hashes. On failures, the configured generator analyzes the saved results in an isolated temporary workspace. Use `--output <path>` or `--summary <path>` to choose project-relative output paths, `--no-analysis` to skip diagnosis, `--dry-run` to preview prompts, or `--only <id>` to run one case. The previous `awd-builder evals <project>` alias remains supported, but it also requires `--harness`.

## Application projects (Spec Kit)

For building an application rather than an agent workflow, `awd-builder app` sets up a project with [GitHub Spec Kit](https://github.com/github/spec-kit) for your coding agent.

1. Write an app plan template into the project:

   ```
   awd-builder app init
   ```

   Edit `<project>/app-workflow-plan.yaml`. Set `harnesses` to one or more of `opencode`, `claude-code`, `codex`, `github-copilot`, `pi`, and `cursor`. `app run` maps these names to Spec Kit integration keys and initializes/installs all selected integrations. Set `folders` and the `extensions` to install (`assess` for idea assessment, `bug` for bug fixing). The older single `integration` field remains supported.

2. Preview, then scaffold:

   ```
   awd-builder app run <project> --dry-run
   awd-builder app run <project>
   ```

   The scaffold installs `uv` if it is missing. On every non-dry-run invocation, it runs `uv tool install --upgrade specify-cli` to install or upgrade Spec Kit to the latest version—even when `specify` is already on `PATH`; `--dry-run` only previews this action. It verifies every requested integration against `specify integration list`, initializes the project with the first integration, and installs the remaining missing integrations and extensions. Because Spec Kit registers extensions only for the active integration, `app run` activates each selected integration to register the extensions for it, then leaves the first integration active. Re-running with the same plan skips extensions that are already installed and refreshes their registrations for the selected integrations. Removing an integration from the plan does not uninstall it. Use `awd-builder sync <project> --plan app-workflow-plan.yaml` to re-sync canonical skills and workflow components for the app's selected harnesses.

## Commands

| Command                        | Purpose                                                           |
| ------------------------------ | ----------------------------------------------------------------- |
| `awd-builder scaffold init [p]` | Write a `workflow-plan.yaml` template into a project               |
| `awd-builder scaffold run [p]`  | Generate canonical workflow files and sync the selected harnesses  |
| `awd-builder evals init [p]`    | Generate routing eval cases in `evals/routing.yaml`                 |
| `awd-builder evals run [p] --harness H` | Run routing evals against a selected harness and save reports |
| `awd-builder evals diagnose [p]` | Reanalyze failed cases from a saved results JSON                     |
| `awd-builder enhance [p] --file FILE --instructions PLAN.md` | Enhance a canonical file from Markdown instructions, then sync |
| `awd-builder sync [p]`           | Sync canonical `.awd-builder/canonical` components to selected harnesses |
| `awd-builder sync [p] --reset`    | Remove manifest-tracked outputs, then rebuild them                   |
| `awd-builder switch <harness> [p]` | Switch active `.agents/` harness and re-sync                        |
| `awd-builder overrides --harness H --agent A` | Create a starter harness-specific agent override YAML |
| `awd-builder app init [p]`      | Write an `app-workflow-plan.yaml` template into a project            |
| `awd-builder app run [p]`       | Scaffold a Spec Kit app for all selected harness integrations        |

`[p]` is an optional project folder and defaults to the current folder.

Run any command with `--help` for all options.

### Passing arguments to workflow commands

Put `$ARGUMENTS` in a canonical command's `instructions` to pass everything the user types after the command name into its prompt. For example:

```yaml
commands:
  - name: review
    description: Review files for bugs and missing tests.
    instructions: |
      Review $ARGUMENTS for bugs and missing tests.
```

Invoking `/review src/auth.ts` passes `src/auth.ts` in place of `$ARGUMENTS`. OpenCode commands also support positional placeholders such as `$1` and `$2` when you need individual arguments. Argument expansion is performed by the target harness, not by `awd-builder`; other harnesses and fallback formats may use different syntax or not support the same expansion. Review the generated command, especially when targeting a harness that uses a prompt or skill fallback.

## Output locations

| Harness | Agents | Skills | Commands |
| --- | --- | --- | --- |
| OpenCode | `.opencode/agents/` | `.agents/skills/` | `.opencode/commands/` |
| Claude Code | `.claude/agents/` | `.claude/skills/` (synced from `.agents/skills/`) | `.claude/commands/` |
| Codex | `.codex/agents/` (TOML) | `.agents/skills/` | `.agents/skills/awd-command-*` fallback |
| GitHub Copilot | `.github/agents/` | `.agents/skills/` | `.github/prompts/` prompt files |
| Pi | `.agents/skills/awd-agent-*` fallback | `.agents/skills/` | `.pi/prompts/` |
| Cursor | `.cursor/agents/` | `.cursor/skills/` (synced from `.agents/skills/`) | `.cursor/commands/` |

All canonical agent and command sources live under `.agents/agents/` and `.agents/commands/`. The generator is currently Claude Code or OpenCode; target harnesses are configured separately in the plan. Eval generation and failure diagnosis use the generator, while routing tests run against the selected target harness. Private memory stays in `.awd-builder/memory/memories.json` and is ignored by git.

The external `skill-creator` and `command-creator` skills are installed by `npx skills` for the selected generator. For Codex and Pi, agents or commands that do not have a native equivalent are exposed as best-effort skills or prompt templates; the sync command reports these fallbacks.

## Development

```
git clone https://github.com/rjasino/awd-builder.git
cd awd-builder
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
python -m unittest discover -s tests
awd-builder --help
```

### Test the checkout in a temporary environment (Windows PowerShell)

To try the current checkout without changing a globally installed `awd-builder`, create a virtual environment outside the repository. Run these commands from the repository root and use a disposable test project; a normal scaffold run can invoke external installers and agent generators.

```powershell
$testRoot = Join-Path $env:TEMP "awd-builder-test-$(Get-Date -Format yyyyMMdd-HHmmss)"
py -3.13 -m venv "$testRoot\venv"
& "$testRoot\venv\Scripts\python.exe" -m pip install -e .
& "$testRoot\venv\Scripts\awd-builder.exe" --version
& "$testRoot\venv\Scripts\awd-builder.exe" scaffold run "C:\path\to\test-project" --dry-run
```

After reviewing the dry run, omit `--dry-run` to scaffold the test project. Change `3.13` to an installed Python version 3.9 or newer if needed. This environment uses the current source checkout and does not replace the global CLI. Removing it does **not** undo files written to the test project.

When finished, remove only the temporary environment:

```powershell
Remove-Item -Recurse -Force "$testRoot"
```

Local testing does not require a Git tag or push. Tag and push only when you intend to publish the tested code.

### Tag and push a release

1. Update `__version__` in `src/awd_builder/__init__.py` to the next unused version (for example, `0.1.6`), then run the tests and review `git status`.
2. Commit the release changes, then create a tag whose version matches `__version__`. Do not reuse an existing tag.

   ```powershell
   git add <the-files-being-released>
   git commit -m "Release v0.1.6"
   git tag v0.1.6
   ```

3. Push the branch and the tag to GitHub:

   ```powershell
   git push origin main
   git push origin v0.1.6
   ```

   Replace `0.1.6` with the version you set, and `main` with the release branch if different. The tag makes the release installable using the version-pinning command in [Install](#install).

Compatibility note: legacy top-level module imports (`awd_builder.lib`, `awd_builder.app`, `awd_builder.enhance`, `awd_builder.overrides`, `awd_builder.switch`) are deprecated shims in 0.3.x and will be removed in 1.0.0; import from `awd_builder.{cli,core,plan,sync,evals,scaffold}` instead.

Source layout (see [docs/architecture.md](docs/architecture.md) for architecture and dependency rules):

| Path                                              | Purpose                                                      |
| ------------------------------------------------- | ------------------------------------------------------------ |
| `src/awd_builder/cli/`                            | Command-line entry point (`main.py`) and thin `commands/`    |
| `src/awd_builder/core/`                           | Dependency-free errors, constants, fs, harnesses, process, state |
| `src/awd_builder/plan/`                           | Plan loading, validation, and route exclusions               |
| `src/awd_builder/sync/`                           | Canonical-to-harness translation, overrides, manifest, enhance |
| `src/awd_builder/evals/`                          | Routing evals (components, cases, runner, analysis, report)  |
| `src/awd_builder/scaffold/`                       | Workflow and Spec Kit application scaffolding                |
| `src/awd_builder/resources/templates/`            | Plan templates                                               |
| `src/awd_builder/resources/skills/eval-creator/`  | Skill that drafts the routing eval file                      |
| `src/awd_builder/resources/skills/workflow-memory/` | Private memory instructions copied into scaffolded workflows |
| `src/awd_builder/resources/commands/`             | Built-in workflow commands copied into projects              |
| `tests/`                                          | Unit, golden-output, help-snapshot, and structure tests      |
| `docs/`                                           | Architecture guide, notes, and plans                         |
