# Bug Assessment: Unable to Retroactively Change Script Runtime Without Regenerating Workflow Components

- **Slug**: retrofit-script-runtime
- **Created**: 2026-12-19T11:03:22+08:00
- **Source**: pasted text
- **Verdict**: valid
- **Severity**: medium

## Report (verbatim or summarized)

> script runtime on already scaffold workflow or let say the user did not change the default and it turns out that script runtime is not available on the machine. I want to change the script runtime without affecting the already generated agents, skills and command.

## Symptom

When a workflow has already been scaffolded (for example, with the default `shell` runtime) and the chosen runtime is unavailable on the target machine (e.g., POSIX `sh` missing on Windows, or `python`/`node` absent), editing `script_runtime` or per-script `runtime` in `workflow-plan.yaml` and re-running `scaffold run` or `sync` does not switch the existing script's runtime or its synced gate commands. The only existing mechanism that migrates script runtimes is `awd-builder enhance` (via an LLM-driven plan update), which requires running the generator rather than deterministically retrofitting the runtime on an already-scaffolded workflow.

## Reproduction

1. Scaffold a workflow with `scripts:` in `workflow-plan.yaml` omitting `script_runtime` (defaults to `shell`), producing `.awd-builder/canonical/scripts/<name>/spec.yaml` (`runtime: shell`, `entrypoint: run.sh`) and `run.sh`, plus canonical agents, skills, and commands.
2. Edit `workflow-plan.yaml` to set `script_runtime: python` (or `node`), or attempt to switch the runtime without regenerating agents, skills, and commands.
3. Run `awd-builder scaffold run` or `awd-builder sync`.
4. Observe that `.awd-builder/canonical/scripts/<name>/spec.yaml` still records `runtime: shell` and `entrypoint: run.sh`, `run.sh` is left in place, and `sync` continues emitting `sh .awd-builder/canonical/scripts/<name>/run.sh` in gate instructions.

## Suspected Code Paths

- `src/awd_builder/scaffold/scripts.py:148-167` — `scaffold_scripts_and_gates()` skips writing `spec.yaml` whenever `spec_path.exists()`, so `spec.yaml` retains the old `runtime` and `entrypoint` even if `workflow-plan.yaml` changes; it also leaves the old entrypoint file on disk and only writes a new starter stub if `entry_path` does not exist.
- `src/awd_builder/sync/gates.py:57-66` — `_script_command()` reads `runtime` and `entrypoint` from canonical `spec.yaml` rather than `workflow-plan.yaml`, so `sync` cannot pick up runtime changes from `workflow-plan.yaml` alone.
- `src/awd_builder/scaffold/workflow.py:163-170` — `scaffold()` preserves existing canonical agents, skills, and commands when their files already exist, which is desirable, but because `scaffold_scripts_and_gates()` does not migrate `spec.yaml` / entrypoints, re-running `scaffold run` cannot retrofit scripts.
- `src/awd_builder/scaffold/enhance.py:382-410` & `src/awd_builder/scaffold/reconcile.py:130-191` — `enhance_workflow()` + `_reconcile_canonical_from_plan()` is currently the only path that migrates `spec.yaml` and entrypoints on runtime change, but it requires invoking the AI generator via `--request`/`--instructions` (no deterministic plan-diff or direct runtime-switch mode) and skips customized/manual scripts unless `--force` is passed.
- `src/awd_builder/scaffold/prompts.py:80-111` — `_format_wiring_context()` embeds the script entrypoint path (e.g., `run.sh`) into initial agent/skill/command prompts; while synced gate blocks are updated by `sync_workflow()`, any inline prose references to the old entrypoint filename in canonical agents/skills/commands would remain untouched if those files are preserved.

## Root Cause Hypothesis

Confidence: high. The `005-script-runtime-option` implementation added `script_runtime` resolution (`resolve_script_runtime` / `resolved_scripts`) and wired it into initial scaffolding (`scaffold_scripts_and_gates`), `sync` (`_script_command`), and LLM-driven `enhance` (`_reconcile_canonical_from_plan`), but left no direct, non-destructive retrofit path for users who already scaffolded a workflow and need to switch `script_runtime` (or per-script `runtime`) without regenerating their canonical agents, skills, and commands.

## Proposed Remediation

**Preferred**: Add a dedicated script-runtime retrofit capability—either a subcommand/flag on `scaffold` (e.g., `awd-builder scaffold runtime <python|shell|node> [--script <name>]`) or a `--from-plan` / script-reconcile mode—that:
1. Updates `script_runtime` (or a specific script's `runtime`) in `workflow-plan.yaml` (or reads the user's updated `workflow-plan.yaml`).
2. Reconciles **only** `.awd-builder/canonical/scripts/<name>/` without touching `.awd-builder/canonical/{agents,skills,commands}/`:
   - Updates `spec.yaml` with the new `runtime` and `entrypoint`.
   - Migrates the entrypoint: if the existing entrypoint matches the unmodified starter stub (via canonical manifest hash or template check), deterministically replaces it with the new runtime's starter stub without calling an LLM, removes the old entrypoint file, and updates `spec.yaml` and `.awd-builder/canonical/manifest.json`. If the script contains custom implementation logic (i.e., modified/customized beyond the starter stub), warn the user and keep the custom script as is (without overwriting or deleting it).
3. Runs `sync_workflow()` so all harness gate/command references (`sh` / `python` / `node`) are updated automatically.

**Alternatives**:
- Extend `scaffold_scripts_and_gates()` (behind a flag such as `--migrate-scripts` on `awd-builder scaffold run`) to detect when an existing `spec.yaml`'s `runtime` differs from `resolved_scripts(plan)`, update `spec.yaml`, replace/migrate the entrypoint, and remove the stale entrypoint while `scaffold()` continues keeping existing agents, skills, and commands. Trade-off: couples retrofitting to `scaffold run`, which may surprise users who expect `scaffold run` to be strictly additive unless gated behind an explicit flag.

**Files likely to change**:
- `src/awd_builder/cli/commands/scaffold.py` (or `src/awd_builder/cli/commands/enhance.py`)
- `src/awd_builder/scaffold/scripts.py`
- `src/awd_builder/scaffold/reconcile.py`
- `tests/scaffold/test_script_runtime.py`

**Tests to add or update**:
- Test retrofitting an already-scaffolded `shell` workflow to `python` and `node` (plan-level and per-script) and verifying `spec.yaml`, entrypoint file (`run.py` / `run.js` created, `run.sh` removed), manifest entries, and synced gate commands are updated.
- Test that existing canonical agents, skills, and commands (including customized ones) are byte-for-byte untouched during the runtime retrofit.
- Test handling of customized script entrypoints (preserved/warned without `--force`, or converted when requested).

## Risks & Considerations

- **Stale inline references in canonical prose**: Synced gate blocks are updated deterministically by `sync_workflow()`, but if generated agents/skills/commands mention `run.sh` in their own markdown body (from `_format_wiring_context` during initial scaffold), keeping those files untouched leaves those inline mentions pointing to `run.sh`. The CLI output should warn if any canonical agent/skill/command still references the old entrypoint filename.
- **Custom script logic**: Deterministically swapping `run.sh` -> `run.py` only works cleanly for unmodified starter stubs; scripts with real logic require either LLM conversion (`_patch_canonical_file`) or user manual translation.

## Open Questions

- Resolved: When retrofitting a script that already has custom implementation logic (not just the starter stub), warn the user and keep the custom script as is, while proceeding with the change for starter-stub scripts.
