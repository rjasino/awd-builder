# Data Model: External Skills Sync & Builder Skills Registry

**Feature**: `007-external-skills-sync` | **Date**: 2026-12-25

## 1. External Skills Declaration (`workflow-plan.yaml`)

Reuses the existing `external_skills` list validated by `workflow_external_skills()` in `src/awd_builder/plan/exclusions.py`.

| Field | Type | Required | Rules |
|---|---|---|---|
| `repo` | `str` | Yes | Valid `owner/repo` identifier (no whitespace) |
| `skill` | `str` | Yes | Lowercase kebab-case skill name; unique across the list |

**Defaulting & Empty Semantics**:
- Omitted or `null`: defaults to `DEFAULT_EXTERNAL_SKILLS` (`anthropics/skills:skill-creator`, `softaworks/agent-toolkit:command-creator`).
- Empty list (`[]`): disables external skill installation and uninstalls any previously tracked external skills on `sync`.
- Explicit `sync.exclude` matching `skill/<name>`: excluded from installation and uninstalled if previously tracked.

## 2. External Skills Ownership Manifest (`.awd-builder/external-skills-manifest.json`)

```json
{
  "version": 1,
  "skills": {
    "skill-creator": [
      ".agents/skills/skill-creator",
      ".claude/skills/skill-creator"
    ],
    "command-creator": [
      ".agents/skills/command-creator",
      ".claude/skills/command-creator"
    ]
  }
}
```

| Field | Type | Validation / Invariants |
|---|---|---|
| `version` | `int` | Must be `1` (missing or corrupt manifest resets safely to empty with no destructive deletes). |
| `skills` | `dict[str, list[str]]` | Maps each tool-installed skill name to sorted, unique POSIX project-relative directory paths. |

**Path Safety Invariants**:
- Every path MUST resolve inside `target` (validated with `_validate_sync_destination()`).
- No path or parent component may be a symlink.

**State Transitions**:
1. **Uninstalled → Installed**: Skill missing from resolved target dir; `npx` succeeds (or copied from staging dir); path added to `manifest["skills"][skill]`.
2. **Installed → Kept**: Skill already exists at resolved target dir; no download performed; existing manifest ownership preserved unchanged.
3. **Installed → Uninstalled**: Tracked path is no longer in the desired `(skill, target_dir)` set (due to removal from `external_skills`, addition to `sync.exclude`, or harness removal); directory deleted via `shutil.rmtree` and path removed from manifest.
4. **Missing → Install Failed (`sync` with `strict=False`)**: Warning emitted; path NOT added to manifest; canonical sync continues.
5. **Missing → Install Failed (`scaffold` with `strict=True`)**: Raises `WorkflowError`.

## 3. Target Skills Directory Set

Computed deterministically per workflow run:

- Start with `[HARNESS_SPECS[h].skills_dir for h in harnesses]` (preserving order, deduplicated).
- Append `TOOLS[generator]["skills_dir"]` if not already in the list (covers `opencode` using `.opencode/skills` during generation while `HARNESS_SPECS["opencode"].skills_dir` is `.agents/skills`).

## 4. Custom Builder Skills Registry (`core/constants.py`)

```python
CUSTOM_BUILDER_SKILLS: tuple[str, ...] = (EVAL_CREATOR_SKILL_NAME,)
DEFAULT_EXCLUDED_ROUTES: tuple[str, ...] = tuple(
    f"skill/{name}" for name in CUSTOM_BUILDER_SKILLS
)
```

- Every entry `<name>` maps to bundled directory `RESOURCES_DIR / "skills" / name` and canonical install target `target / CANONICAL_SKILLS / name`.
- `pyproject.toml` `package-data` already covers `resources/skills/<name>/*.md` (verified by `tests/test_package_data.py`).
