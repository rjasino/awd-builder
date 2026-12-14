---
name: workflow-enhance
description: Enhance an existing awd-builder workflow across process (SOP/blueprint), plan (workflow-plan), or component (canonical files) layers without destroying unrelated work. Use when the user asks to add, remove, or modify workflow steps, agents, skills, commands, scripts, gates, or canonical prompts.
---

# Workflow Enhancement

Use this skill to route any workflow change through the right layer in `.awd-builder` so `blueprint.yaml`, `workflow-plan.yaml`, `.awd-builder/canonical/`, and synced harness outputs stay consistent without overwriting unrelated or manually customized files.

## 1. Classify the Request

Determine which layer the requested change belongs to:

- **`process`** — Adds, removes, or changes business process steps, rules, actors, or human approvals in the SOP.
  - Cascade: `blueprint.yaml` $\rightarrow$ `workflow-plan.yaml` (incremental patch) $\rightarrow$ affected `.awd-builder/canonical/` files $\rightarrow$ `awd-builder sync`.
- **`plan`** — Adds, removes, or rewires agents, skills, commands, scripts, or gates without changing the underlying SOP.
  - Cascade: `workflow-plan.yaml` (incremental patch) $\rightarrow$ affected `.awd-builder/canonical/` files $\rightarrow$ `awd-builder sync`.
- **`component`** — Adjusts instructions, prompts, script logic, or gate config in one or more existing canonical files under `.awd-builder/canonical/{agents,skills,commands,scripts,gates}`.
  - Cascade: `.awd-builder/canonical/...` $\rightarrow$ `awd-builder sync`.

## 2. Prefer the `awd-builder enhance` CLI When Available

If `awd-builder` is available in the shell, prefer running it so validation, `canonical-manifest.json` customization protection, diffs, and harness syncing run deterministically:

```bash
# Auto-classify and confirm diffs interactively (or pass --approve):
awd-builder enhance --request "<change description>" --scope auto

# Or from a Markdown enhancement plan:
awd-builder enhance --instructions path/to/enhancement.md --scope auto

# Target a single canonical file directly:
awd-builder enhance --file .awd-builder/canonical/agents/<name>.md --instructions path/to/enhancement.md
```

Useful flags:
- `--scope process|plan|component` to override auto-classification.
- `--sop-file <path>` (repeatable) to include updated SOP documents during a `process` change.
- `--dry-run` to inspect the classification and prompts without modifying files.
- `--force` to allow updating canonical files marked `customized` or `manual` in `.awd-builder/canonical-manifest.json`.
- `--prune` to remove orphaned unchanged canonical files when components are removed from `workflow-plan.yaml`.

## 3. Non-Destructive Rules for Direct Edits

If you are applying edits directly in-session instead of invoking the CLI:
1. **Never skip upward layers**: If a change alters SOP steps/rules, update `blueprint.yaml` first, then patch only the affected entries in `workflow-plan.yaml`, then patch only the affected canonical files.
2. **Preserve unrelated entries**: Keep existing `name`, `generator`, `harnesses`, `model`, `sync`, `evals`, `external_skills`, `folders`, and unaffected components in `workflow-plan.yaml` intact.
3. **Respect `.awd-builder/canonical-manifest.json`**: Before modifying or deleting a canonical file, check its manifest status. If `origin == "manual"` or its SHA-256 differs from the recorded hash (`customized`), warn the user and ask before overwriting.
4. **Always sync afterward**: Run `awd-builder sync` so all configured harness directories (`.claude/`, `.opencode/`, `.codex/`, `.cursor/`, `.github/`, `.pi/`, `.agents/`) stay up to date.
