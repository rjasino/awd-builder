# Bug Assessment: Phase C — Safety and Robustness (`scaffold` & `app`)

- **Slug**: phase-c-safety-robustness
- **Created**: 2026-12-20T01:45:00+08:00
- **Source**: pasted text (`docs/improvement-opportunities.md`, Phase C: C1–C4, plus §1 #5–6 and §3.7)
- **Verdict**: valid
- **Severity**: medium

## Report (verbatim or summarized)

From `docs/improvement-opportunities.md` (Phase C: safety and robustness, P2):

> - **C1.** `scaffold`: snapshot the tree before/after each generator call (or generate in a temp workspace and copy back the target file); fail or warn if files outside the expected path changed.
> - **C2.** Gate automatic `uv` installation behind a flag or confirmation (`scaffold/app.py`); keep `--dry-run` text.
> - **C3.** `supported_integrations`: prefer machine-readable output if `specify` offers it; raise a clear error when zero rows parse.
> - **C4.** (Optional) Generate independent components concurrently in `scaffold/workflow.py` with a worker limit and ordered output.

Related findings in §1 and §3.7:
- §1 #5: "`scaffold` generation (`scaffold/workflow.py`, `AGENT_TIMEOUT=900`) still runs with `write=True` in the real directory without a post-run changed-files check. `reconcile.py` uses a temp dir only for part of the flow."
- §1 #6: "`supported_integrations` parses a box-drawing table by regex (`scaffold/app.py:136` still uses `INTEGRATION_ROW`). It returns an empty list silently, so the error message lists no supported keys."
- §3.7: "`uv` auto-install via `irm | iex` / `curl | sh`: Open (`scaffold/app.py:26,120`, no confirmation flag). Sequential scaffold generation: Open (`scaffold/workflow.py:68,138`)."

## Symptom

1. **C1 (Unguarded generator writes)**: `scaffold()` invokes `run_agent(..., write=True)` directly in the real `target` directory without verifying which files were added, modified, or deleted. An agent writing outside its intended `rel_path` / `script_rel` goes undetected.
2. **C2 (Ungated `uv` auto-install)**: When `uv` is missing and `dry_run=False`, `ensure_tools()` immediately executes `irm https://astral.sh/uv/install.ps1 | iex` (Windows) or `curl -LsSf https://astral.sh/uv/install.sh | sh` (POSIX) without user confirmation or an opt-in CLI flag.
3. **C3 (Fragile `specify integration list` parsing)**: `supported_integrations()` parses box-drawing table rows (`│ ... │`) by regex and silently returns `[]` if zero rows match, causing `check_integration()` to report `"Supported keys: "` with an empty list.
4. **C4 (Sequential component generation)**: `scaffold()` generates every component and script implementation sequentially with `AGENT_TIMEOUT = 900`, causing total runtime to scale linearly with component count.

## Reproduction

1. **C1**: Run `awd-builder scaffold run <target>` with a plan whose generator agent edits an unrelated file in `<target>` in addition to `rel_path`; `scaffold()` records `rel_path` and exits cleanly without warning or failing on the unexpected change.
2. **C2**: On a machine without `uv` on `PATH`, run `awd-builder app run <target>` (without `--dry-run`); `ensure_tools()` executes `UV_INSTALL_COMMAND` immediately without prompting or requiring a flag.
3. **C3**: Mock or run `specify integration list` returning output without `│ <key> │` rows (e.g., ASCII `|` borders or changed formatting); `supported_integrations()` returns `[]` and `check_integration()` fails with an empty `Supported keys: ` suffix.
4. **C4**: Run `awd-builder scaffold run <target>` on a plan with multiple missing components; `run_agent()` is called one at a time in the `for kind, item in components(plan):` and `for script in created_scripts:` loops.

## Suspected Code Paths

- `src/awd_builder/scaffold/workflow.py:48-245` (`scaffold`, `AGENT_TIMEOUT = 900`) — `for kind, item in components(plan):` (line 138) and `for script in created_scripts:` (line 201) call `run_agent(generator, ..., target, write=True, timeout=AGENT_TIMEOUT, model=default_model)` directly in `target` sequentially (lines 177-179, 213-215) with no post-run tree diff or temp-workspace isolation.
- `src/awd_builder/scaffold/reconcile.py:282-309` — backs up and restores `.awd-builder/canonical` and `manifest.json` using `tempfile.TemporaryDirectory()`, but does not detect writes outside `.awd-builder/canonical`.
- `src/awd_builder/scaffold/app.py:26-30,109-125,251-253` — `UV_INSTALL_COMMAND` and `ensure_tools(dry_run)` run the remote installer unconditionally when `uv` is not found and `dry_run=False`.
- `src/awd_builder/cli/commands/app.py:24-35,44-58` — `awd-builder app run` CLI parser and handler; currently has `--plan` and `--dry-run`, no `--install-uv` / confirmation option.
- `src/awd_builder/scaffold/app.py:24,136-158` — `INTEGRATION_ROW` regex (`r"^│\s*([a-z0-9][a-z0-9-]*)\s*│"`), `supported_integrations()`, and `check_integration()`.

## Root Cause Hypothesis

All four issues stem from initial scaffolding ergonomics prioritizing the happy path over defensive boundaries:
- `scaffold()` relies solely on prompt instructions to constrain `run_agent(..., write=True)` rather than isolating or verifying filesystem side effects, and loops synchronously over components.
- `ensure_tools()` automates `uv` bootstrapping unconditionally instead of requiring explicit user consent.
- `supported_integrations()` couples directly to `specify integration list`'s human-readable Rich table format instead of JSON output or explicit parse-failure reporting.

Confidence: **high** (all four behaviors are directly observed in `scaffold/workflow.py` and `scaffold/app.py`).

## Proposed Remediation

**Preferred**:
- **C1**: Add an in-place filesystem snapshot/diff helper around each `run_agent(..., write=True)` call in `scaffold/workflow.py`. Snapshot `(relative_path, size, mtime_ns)` (or content hash) of `target` before and after generation (ignoring `.git/` and `.awd-builder/` internal state outside the expected output), and fail with `WorkflowError` (or record a failure in `failures`) if any file outside the expected `rel_path` / `script_rel` was created, modified, or deleted.
- **C2**: Update `ensure_tools(dry_run, *, install_uv=False)` and `scaffold_app(..., install_uv=False)` in `scaffold/app.py`, and add `--install-uv` to `awd-builder app run` in `cli/commands/app.py` (no interactive `input()` prompt). When `uv` is missing and `install_uv=False`, raise `WorkflowError` with manual installation instructions and the `--install-uv` hint. Preserve the existing `--dry-run` output (`"  would install uv with the official installer"`).
- **C3**: Verified that `specify integration list --help` only accepts `--catalog` and `--help` (no `--json` flag). Broaden `INTEGRATION_ROW` in `scaffold/app.py` to accept both box-drawing `│` and ASCII `|` borders, and raise `WorkflowError` in `supported_integrations()` when zero integration keys (excluding `"none"`) parse instead of returning `[]` silently.
- **C4 (Deferred)**: Defer concurrent component generation to a follow-up (or keep sequential by default) so C1–C3 land cleanly without per-component snapshot races or rate-limit contention.

**Alternatives**:
- For C1, always copy the project to a `TemporaryDirectory` before each `run_agent` call and copy back only `rel_path` / `script_rel`. *Trade-off*: stronger isolation (prevents stray writes even on failure), but slower on large repositories and requires deciding which files/directories to copy into the temp workspace.
- For C2, prompt with `input("Install uv? [y/N]")` when a TTY is attached. *Trade-off*: inconsistent with the rest of `awd-builder`'s non-interactive CLI.

**Files likely to change**:
- `src/awd_builder/scaffold/workflow.py`
- `src/awd_builder/scaffold/app.py`
- `src/awd-builder/cli/commands/app.py`
- `tests/scaffold/test_app.py`
- `tests/cli/test_cli.py`
- `tests/scaffold/test_workflow_safety.py` (or existing `tests/scaffold/test_sop_generation.py` / `tests/scaffold/test_scripts_gates.py`)

**Tests to add or update**:
- C1: Test that `scaffold()` succeeds when only `rel_path` / `script_rel` is written, and fails (`WorkflowError`) when `run_agent` modifies, deletes, or creates an unexpected file in `target`.
- C2: Test `ensure_tools(dry_run=False)` when `uv` is missing: raises `WorkflowError` without `install_uv=True`, runs `UV_INSTALL_COMMAND` when `install_uv=True`, and preserves `dry_run=True` output.
- C3: Test `supported_integrations()` with box-drawing `│` and ASCII `|` table rows, `"none"` filtering, and zero-row parse failure raising `WorkflowError`.

## Risks & Considerations

- **C2 backward compatibility**: Existing users/scripts relying on `awd-builder app run` auto-installing `uv` without a flag will now receive a `WorkflowError` unless they pass `--install-uv`. Existing tests in `tests/scaffold/test_app.py` should be checked/updated if they mock `uv` as missing.
- **C3 CLI compatibility**: `specify-cli` currently has no `--json` flag on `integration list`; table parsing must handle both `│` and `|` borders and fail explicitly when empty.
- **C1 + future C4**: If concurrent generation is added later, per-component in-place snapshotting would race; a future C4 change should either isolate workers in temp workspaces or snapshot once around the batch.

## Open Questions

None — all decisions resolved:
- **C1**: In-place before/after tree snapshot; fail with `WorkflowError` on unexpected file changes.
- **C2**: Explicit `--install-uv` CLI flag (no `input()` prompt); preserve `--dry-run` text.
- **C3**: Confirmed `specify integration list` has no `--json` option; broaden table regex (`│` / `|`) and raise `WorkflowError` on zero parsed keys.
- **C4**: Deferred to keep C1–C3 focused and avoid snapshot/rate-limit contention.
