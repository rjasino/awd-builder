---
name: workflow-memory
description: Manage the user's private, project-local workflow memory. Use before relevant work to recall context, whenever the user asks to remember, recall, forget, compact, export, or import information, and when asking permission to save useful new information.
---

# Workflow Memory

Use this skill as the single source of truth for memory behavior in this workflow. The memory is local to the project and private to the user; it is not part of the workflow's version-controlled configuration.

## Storage (3-Layer Context Model)

- **Layer 1 (shared, version-controlled):** Canonical workflow files under `.awd-builder/canonical/` (including `onboarding.yaml` on SOP workflows).
- **Layer 2 (private, local structured profile):** `.awd-builder/memory/profile.json`, populated by `/onboard`. Load its `user` and `context` fields before relevant work.
- **Layer 3 (private, local learned memory):** `.awd-builder/memory/memories.json`. The scaffold adds `.awd-builder/memory/` to `.gitignore` and initializes an empty store.
- The `memories.json` store is UTF-8 JSON with this shape:

  ```json
  {
    "version": 1,
    "memories": [
      {
        "id": "UUID",
        "created_at": "UTC ISO-8601 timestamp",
        "updated_at": "UTC ISO-8601 timestamp",
        "category": "preference | decision | convention | context | fact",
        "source": "conversation | onboarding | import",
        "content": "One concise, self-contained fact or preference",
        "tags": ["optional", "lowercase-tags"]
      }
    ]
  }
  ```

  `category` and `source` are optional so existing `version: 1` entries remain valid without migration.

- If the file does not exist, treat memory as empty. Create the directory and valid store only when the user approves a save or explicitly requests an operation that needs it.
- If the file is malformed or has an unsupported version, do not overwrite or try to repair it silently. Tell the user what is wrong and ask how they want to proceed.
- Preserve all unrelated entries and metadata when changing the store. Use a new UUID for each distinct memory and UTC timestamps. Do not store credentials, API keys, or other secrets.

## Consent and automatic recall

1. Before relevant work, read `.awd-builder/memory/profile.json` (if present) for baseline context, then inspect `memories.json` and recall only entries relevant to the current request (filtering by `category`, `tags`, or topic). Do not expose unrelated memories or dump the full store into the conversation.
2. When a meaningful, potentially reusable preference, decision, project convention, or fact is discovered or discussed, ask the user whether they want it saved. State the proposed memory clearly. Do not save unless the user explicitly agrees; a refusal means do not save it.
3. Do not interrupt for transient details that have no likely future value. Never infer consent from the user's disclosure alone.
4. If the user asks to save something, remember it without asking for a second confirmation. If the request or proposed content is ambiguous, clarify it first.

## Operations

Use the `/memory` command, the user's direct request, or this skill to perform these operations:

- **Remember:** Save only user-approved information. Write a concise, self-contained entry with appropriate tags. Avoid duplicates; if a matching entry exists, update it only when the user asked to revise it.
- **Recall:** With a topic or query, return the relevant entries and their IDs. With no query, list the stored entries. If there are no matches, say so without inventing an answer.
- **Forget:** Remove only the entry or entries the user identifies. If the target is ambiguous, show candidates and ask which to remove. Report what was removed.
- **Compact:** Review entries for redundancy and propose a compacted version that preserves meaning and useful distinctions. Show the proposed changes and get approval before replacing or deleting source entries. Never discard unique information merely to shorten the file.
- **Export:** Export the complete local user data (`profile.json` and `memories.json`) to a user-specified destination as a portable JSON bundle (version 2):

  ```json
  {
    "format": "awd-builder-workflow-memory",
    "version": 2,
    "exported_at": "UTC ISO-8601 timestamp",
    "profile": {},
    "memories": []
  }
  ```

  Set `profile` to `null` when `.awd-builder/memory/profile.json` does not exist. If the user explicitly asks for memories only or profile only, export only the requested part. Do not export without a destination. Tell the user that the exported file contains private information and may be tracked if saved inside a repository.
- **Import:** Read only a bundle with `"format": "awd-builder-workflow-memory"` and a supported version (`1` or `2`):
  - **Version 1 bundles** contain `memories` only.
  - **Version 2 bundles** contain both `profile` and `memories`.
  - **Memories:** Merge by ID without deleting existing local entries. Ignore exact duplicate IDs; if an imported ID conflicts with different content, preserve both by assigning the imported entry a fresh UUID.
  - **Profile (when present and non-null):** Validate `"version": 1` on the profile object. If no local `profile.json` exists, save it directly (allowing users to restore completed onboarding on a new machine). If a local `profile.json` already exists, show a concise diff summary and ask the user whether to keep local, overwrite, or merge before changing it.
  - Report profile import status and how many memory entries were added, skipped, or had IDs changed. Never replace local memories wholesale.

## Safe file updates

- Validate the complete JSON before writing it. Preserve the top-level version and all unrelated entries.
- For a save or import, write the full updated JSON back to the memory file; do not leave partial JSON behind. If the available file tools support a temporary file and rename, use that pattern.
- Never copy private memory into agent/skill/command files, plans, evals, logs, or other version-controlled files.
