# Interface Contract: External Skills Sync & Builder Skills Registry

**Feature**: `007-external-skills-sync` | **Date**: 2026-12-25

## CLI Behavior Contracts

### 1. `awd-builder sync [path] [--plan <file>] [--dry-run] [--force] [--reset]`

- For **workflow plans** (`normalized.kind == "workflow"`):
  1. Ensures planned folders exist (existing behavior).
  2. Synchronizes declared `external_skills` across all deduplicated harness `skills_dir`s (+ generator `skills_dir` if different):
     - Uninstalls any manifest-tracked skill path no longer desired (removed from `external_skills`, matched by explicit `sync.exclude`, or harness removed).
     - Keeps existing directories without calling `npx`.
     - Installs missing skills (fetching each missing skill at most once per run) and copies to remaining missing target dirs.
     - Updates `.awd-builder/external-skills-manifest.json` (skipped in `--dry-run`).
     - On missing `npx` or failed download: prints a `warning:` message, does not record failed paths in the manifest, and continues syncing canonical files (exit code `0` if canonical sync succeeds).
  3. Syncs canonical workflow files (existing behavior).
- For **app plans** (`normalized.kind == "app"`): skips external skill synchronization cleanly.
- In **`--dry-run`**: reports `would remove`, `would keep existing`, and `would run` / `would copy` actions without invoking `npx`, modifying skill directories, or writing the manifest.

### 2. `awd-builder scaffold run [path]`

- Copies missing files for every skill in `CUSTOM_BUILDER_SKILLS` from bundled resources into `.awd-builder/canonical/skills/<name>` (preserving existing customized files).
- Calls `ensure_external_skills(target, plan, harnesses=harnesses, dry_run=dry_run, strict=True)`:
  - Same install/deduplication/uninstall/manifest semantics as `sync`.
  - On missing `npx` or failed install, raises `WorkflowError` (non-zero exit code).

### 3. `awd-builder scaffold init [path] [--template <preset>]`

- Writes `workflow-plan.yaml` containing an explicit, uncommented `external_skills:` block listing the default helpers (`skill-creator`, `command-creator`) for the general template and all presets (`operations`, `research`, `software`).

## Internal Helper Contract (`sync/engine.py`)

```python
def ensure_external_skills(
    target: Path | str,
    plan: dict[str, Any],
    *,
    harnesses: list[str] | tuple[str, ...] | None = None,
    dry_run: bool = False,
    strict: bool = False,
) -> list[str]:
```

- **Side effects**: reads/writes `.awd-builder/external-skills-manifest.json`, creates/copies/removes validated skill directories under `target`, invokes `npx` only when at least one declared skill is missing and not dry-run.
- **Returns**: list of skill names installed (or that would be installed in dry-run).
- **Errors**:
  - Symlink / path escape: always raises `WorkflowError` (even when `strict=False`).
  - Missing `npx` or subprocess failure: raises `WorkflowError` when `strict=True`; emits warning via `get_reporter().warn(...)` and continues when `strict=False`.
