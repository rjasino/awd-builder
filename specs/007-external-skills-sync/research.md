# Research: External Skills Sync & Builder Skills Registry

**Feature**: `007-external-skills-sync` | **Date**: 2026-12-25

## Decision 1: Separate Ownership Manifest for External Skills

- **Decision**: Track tool-installed external skill directories in `.awd-builder/external-skills-manifest.json` (`{"version": 1, "skills": {"<skill>": ["<rel-path>", ...]}}`), separate from `.awd-builder/sync-manifest.json`.
- **Rationale**: `sync-manifest.json` uses a `version: 1` flat file-to-SHA256 schema (`files: {rel_path: sha256}`) used by `--reset` and conflict detection. External skills are third-party directory trees installed via `npx skills add`, not generated canonical files. A dedicated manifest prevents breaking existing `sync-manifest.json` consumers or `--reset` semantics while providing exact ownership tracking for safe uninstall-on-removal.
- **Alternatives considered**:
  - Embedding an `external_skills` key in `sync-manifest.json`: risks breaking existing code/tests that assume `sync-manifest.json` only contains canonical outputs and `version: 1`.
  - Deleting external skill folders without a manifest: violates safety guarantees (could delete unmanaged user-authored skills sharing the same name).

## Decision 2: Deduplicated Target Resolution & Install-Once-Then-Copy

- **Decision**: Compute unique target `skills_dir` paths from `[HARNESS_SPECS[h].skills_dir for h in harnesses]` plus `TOOLS[generator]["skills_dir"]` when the generator is present and differs (e.g., `opencode` uses `.opencode/skills` during generation while `HARNESS_SPECS["opencode"].skills_dir` is `.agents/skills`). For each missing skill, fetch it once via `npx --yes skills add <repo> --skill <skill> -a <agent> --copy -y` into a temporary staging directory (or the first missing target when staging is not needed) and copy the resulting skill folder into each missing target `skills_dir`.
- **Rationale**:
  - Harnesses `opencode`, `codex`, `github-copilot`, `pi`, and `antigravity` all share `.agents/skills`; deduplicating guarantees at most one copy there.
  - Installing once per skill avoids redundant network calls when both `claude-code` (`.claude/skills`), `cursor` (`.cursor/skills`), and `.agents/skills` targets are active.
  - Staging or copying also works uniformly for harnesses that do not have a dedicated generator entry in `TOOLS` (such as `pi`, `cursor`, `github-copilot`).
- **Alternatives considered**:
  - Running `npx skills add` once per harness: slow, redundant, and brittle when a harness has no `TOOLS[name]["skills_agent"]` mapping.
  - Installing only for `plan.generator`: rejected by user decision; user wants external skills synced to every configured harness.

## Decision 3: Asymmetric Error Handling (`sync` vs. `scaffold`)

- **Decision**: `ensure_external_skills()` accepts `strict: bool = False`.
  - `sync` passes `strict=False`: if `npx` is missing or `run_checked` fails, emit a warning via `get_reporter().warn(...)`, skip recording failed paths in the manifest, and continue syncing canonical files (exit code `0`).
  - `scaffold` passes `strict=True`: raises `WorkflowError` on missing `npx` or failed install because `scaffold` prompts reference `skill-creator` and `command-creator` during component generation.
- **Rationale**: Matches user decision #2 (warn and continue during `sync`) while preserving strictness where generation depends on the helper skills.
- **Alternatives considered**:
  - Always failing on `npx` error: blocks offline `sync` of local canonical files.
  - Always warning on `scaffold`: allows component generation to run with missing authoring skills and produce degraded prompts.

## Decision 4: Pre-Existing Untracked Skill Directories

- **Decision**: Only record paths in `.awd-builder/external-skills-manifest.json` when `awd-builder` itself installs them (or if already tracked in the manifest). Pre-existing untracked directories are left alone during both install (kept) and uninstall (never deleted).
- **Rationale**: Matches the ownership safety model of `sync-manifest.json` and avoids accidentally deleting user-authored skills that happen to share a name with a removed `external_skills` entry.
- **Alternatives considered**:
  - Auto-adopting existing directories matching `external_skills`: risks deleting user-owned directories in projects that manually installed skills with the same name.

## Decision 5: `CUSTOM_BUILDER_SKILLS` Single Source of Truth

- **Decision**: Add `CUSTOM_BUILDER_SKILLS: tuple[str, ...] = (EVAL_CREATOR_SKILL_NAME,)` in `src/awd_builder/core/constants.py`, keep `EVAL_CREATOR_SKILL_NAME` and `EVAL_CREATOR_DIR` for backward compatibility, derive `DEFAULT_EXCLUDED_ROUTES = tuple(f"skill/{name}" for name in CUSTOM_BUILDER_SKILLS)`, loop over `CUSTOM_BUILDER_SKILLS` in `scaffold/workflow.py`, and validate every entry in `tests/test_package_data.py`.
- **Rationale**: Centralizes custom builder skills in one data-driven tuple so adding future custom builder skills requires only adding the resource directory and one tuple entry.
- **Alternatives considered**:
  - Leaving `eval-creator` hardcoded in three places: requires repetitive edits for each new custom builder skill.
