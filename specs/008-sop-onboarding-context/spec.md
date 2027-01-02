# Feature Specification: SOP Onboarding & Layered Context

**Feature Branch**: `[008-sop-onboarding-context]`

**Created**: 2026-12-28

**Completed**: 2027-01-02

**Status**: Complete

**Input**: User description: "Read onboarding-plan.md and create specs"

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Required SOP Onboarding Before Workflow Use (Priority: P1)

A team member starts using a newly generated SOP-based workflow for the first time. Before any workflow agent or command executes work, the workflow requires the user to complete a guided onboarding session that introduces prerequisites, fixed rules, human approval checkpoints, and a checklist, and collects the baseline role and domain context the workflow needs. Once completed, the user's structured local profile is saved privately on their machine and automatically loaded as baseline context on subsequent runs.

**Why this priority**: Establishing baseline context before meaningful work starts is the core motivation of the feature and prevents agents from acting without required domain or user context.

**Independent Test**: Scaffold an SOP-based workflow with onboarding marked as required, attempt to run a workflow agent or command before onboarding is completed (confirm it stops and directs the user to start onboarding), run the onboarding flow to provide all required answers, then run the agent or command again and verify it proceeds with the captured context.

**Acceptance Scenarios**:

1. **Given** an SOP-based workflow is scaffolded with onboarding marked as required and the user has not completed onboarding, **When** the user invokes any workflow agent or command other than onboarding or memory management, **Then** the workflow stops before performing task work and directs the user to complete onboarding (or import an existing profile bundle).
2. **Given** an un-onboarded user starts onboarding, **When** they acknowledge the workflow prerequisites, rules, and checklist and provide values for every required profile field, **Then** their structured local profile is marked complete with a timestamp and the current onboarding schema version.
3. **Given** a user has completed onboarding, **When** they invoke a workflow agent or command, **Then** the onboarding check passes and the agent receives their structured profile as baseline context before consulting learned memories.
4. **Given** a workflow is created without an SOP blueprint (for example from a starter template), **When** it is scaffolded, **Then** onboarding artifacts and the blocking onboarding check are not installed.

---

### User Story 2 - Optional Onboarding Mode (Priority: P2)

A workflow author defines an SOP-based workflow where onboarding is helpful for richer context but should not block first-time users. When onboarding is marked as not required, users still receive the onboarding guide, command, schema, and local profile, and can run onboarding whenever they want without being blocked from using workflow agents or commands.

**Why this priority**: Authors need flexibility to offer guided context setup on lower-risk SOP workflows without imposing a mandatory gate on every user.

**Independent Test**: Scaffold an SOP-based workflow with onboarding marked as not required, confirm onboarding files are installed, invoke a workflow agent or command without completing onboarding (confirm it proceeds without blocking), then complete onboarding and confirm the agent uses the saved profile on subsequent runs.

**Acceptance Scenarios**:

1. **Given** an SOP-based workflow defines onboarding as not required, **When** the workflow is scaffolded and synced, **Then** the onboarding schema, onboarding guide, onboarding command, and initial local profile are installed, and no blocking onboarding check is injected into agents or commands.
2. **Given** an SOP-based workflow defines onboarding as not required and the user has not completed onboarding, **When** the user invokes a workflow agent or command, **Then** the agent proceeds normally without blocking.
3. **Given** the user later chooses to run onboarding on that optional workflow, **When** they finish onboarding, **Then** their saved local profile is used as baseline context on future runs.

---

### User Story 3 - Capture & Evolve Onboarding in SOP Blueprints (Priority: P2)

A workflow author creates or updates an SOP blueprint. During blueprint extraction and review, onboarding metadata (whether it is required, schema version, target audience, prerequisites, checklist, and typed profile fields) is captured in the domain blueprint alongside process steps. When the SOP later changes and the onboarding schema version increases, existing users are prompted to complete only the newly added or missing required fields without losing their previously saved answers.

**Why this priority**: Keeping onboarding definitions coupled to the SOP blueprint ensures baseline context evolves safely as business processes change while protecting existing users from re-answering everything.

**Independent Test**: Create an SOP blueprint with onboarding version 1, complete onboarding with saved answers, update the blueprint to onboarding version 2 with one additional required field, re-sync/update the workflow, verify existing users keep prior answers and are prompted to update only for the new required field, and confirm the profile advances to version 2 once updated.

**Acceptance Scenarios**:

1. **Given** an author runs blueprint creation from an interview or SOP documents, **When** the blueprint is generated, **Then** it includes a domain-only onboarding section with audience, prerequisites, checklist, requiredness flag, schema version, and typed profile fields (without technical component definitions).
2. **Given** a blueprint contains an invalid onboarding definition (for example duplicate field keys, an unsupported field type, a choice field with no choices, or a non-positive schema version), **When** the blueprint is validated, **Then** validation fails with an actionable error message.
3. **Given** a user completed onboarding at schema version 1 and the workflow's onboarding schema advances to version 2 with a new required field, **When** the user checks onboarding status or attempts work under required mode, **Then** the workflow preserves prior answers and prompts the user to run the onboarding update flow for only the newly added or missing required field.

---

### User Story 4 - Portable Export & Import of Profile and Memories (Priority: P3)

A user moving to a new machine or sharing their own setup across clones wants to carry both their structured local profile (including onboarding completion) and their learned memories in a single portable file. Exporting produces a portable bundle containing both layers with a privacy warning, and importing restores them safely—supporting both new combined bundles and older memories-only bundles without silently overwriting local data.

**Why this priority**: Because local profile and learned memories are excluded from version control, portability prevents users from repeating onboarding or losing accumulated context when changing machines.

**Independent Test**: Complete onboarding and save several learned memories (with optional categories), export a portable bundle, open a fresh local copy with no profile or memories, import the bundle via the memory command (confirming it is not blocked by required onboarding), and verify both onboarding status and learned memories are restored accurately.

**Acceptance Scenarios**:

1. **Given** a user has a local profile and learned memories, **When** they export local memory data to a destination path, **Then** the system writes a portable version 2 bundle containing both the profile and all memories and warns that the file contains private user data.
2. **Given** a user is on a fresh machine with no local profile and onboarding is required, **When** they import a version 2 bundle containing a completed profile, **Then** the memory command is allowed to run, restores the profile and memories, and satisfies the onboarding check.
3. **Given** a user already has a local profile and imports a version 2 bundle with a different profile, **When** import runs, **Then** the system shows a concise difference summary and asks whether to keep local, overwrite, or merge before modifying the local profile.
4. **Given** a user imports an older version 1 bundle containing only memories, **When** import runs, **Then** the memories are merged safely by identifier without deleting existing local entries or failing due to the missing profile section.

---

### Edge Cases

- A user resets onboarding: clearing their local profile requires confirmation and must **not** delete their learned memories.
- A user's local profile or memory file is malformed or uses an unsupported format version: the system must not silently overwrite it; it must report the issue and ask how to proceed.
- An older SOP blueprint lacks an explicit onboarding section: scaffolding generates a minimal default onboarding schema derived from the blueprint's summary and actors so the SOP workflow still gets onboarding.
- Manual edits to the onboarding schema file on disk: scaffolding updates the schema only when the blueprint declares a strictly higher schema version, preserving existing customizations when the version is unchanged.
- Privacy and secret hygiene: onboarding prompts and memory workflows must never store credentials, API keys, passwords, or secrets in local profile files, learned memories, or version-controlled files.
- Re-running scaffolding or sync with unchanged inputs: remains idempotent and leaves existing completed local profiles untouched.
- Existing learned memory entries without optional category or source fields: continue to load and merge normally without migration errors.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST support a three-layer context model in SOP workflows: (1) shared, version-controlled domain context including an onboarding schema, (2) a private, local structured profile populated through onboarding, and (3) private, local learned memories for ongoing facts and preferences.
- **FR-002**: Blueprint creation and update prompts MUST capture an optional domain-only onboarding section under the SOP specification containing requiredness, schema version, audience, prerequisites, checklist items, and typed profile fields without introducing workflow component definitions into the blueprint.
- **FR-003**: Blueprint validation MUST verify the onboarding section when present: `required` must be a boolean, `schema_version` must be a positive integer, list fields must contain non-empty strings, and each profile field must have a unique valid key, non-empty label, supported type (`string`, `boolean`, `list`, or `choice`), boolean requiredness, optional non-empty description, and non-empty choices when the type is `choice`.
- **FR-004**: Scaffolding MUST install onboarding artifacts (canonical onboarding schema, onboarding skill, onboarding command, and initial local profile marked incomplete) **only** for SOP-based workflows (whether the SOP is inline or referenced from a blueprint). Non-SOP workflows MUST NOT receive these onboarding files or onboarding gates.
- **FR-005**: When an SOP workflow lacks an explicit onboarding section, scaffolding MUST produce a minimal default onboarding schema derived from the SOP summary and actors.
- **FR-006**: Scaffolding MUST update an existing canonical onboarding schema only when the incoming schema version is strictly higher than the existing version; otherwise it MUST preserve the existing schema file. Existing local profile files MUST NOT be overwritten during scaffolding.
- **FR-007**: The onboarding skill and command MUST support `start` (guided walkthrough, checklist acknowledgment, and required field collection), `status` (completion, schema version drift, and missing fields), `update` (prompt only for newly added or missing required fields while preserving existing answers), and `reset` (confirmation-gated clear of profile only, preserving learned memories).
- **FR-008**: When the onboarding schema defines `required: true` (the default), syncing MUST inject a pre-execution onboarding check into all rendered workflow agents and commands except the onboarding command and the memory command.
- **FR-009**: When the onboarding schema defines `required: false`, syncing MUST NOT inject the blocking onboarding check; onboarding artifacts MUST remain installed so users can optionally complete onboarding to enrich context.
- **FR-010**: The system MUST reserve the built-in onboarding skill and command names so user-defined workflow components cannot silently collide with them.
- **FR-011**: Local profile and learned memories MUST both live under the existing ignored local memory directory so neither is committed to version control by default.
- **FR-012**: Learned memory entries MUST support optional `category` (`preference`, `decision`, `convention`, `context`, or `fact`) and `source` (`conversation`, `onboarding`, or `import`) attributes while remaining backward-compatible with existing entries that omit them.
- **FR-013**: Memory export MUST produce a portable version 2 bundle containing both the local profile (or null if absent) and all learned memories, support optional profile-only or memories-only export when explicitly requested, and warn users that the exported file contains private data.
- **FR-014**: Memory import MUST accept both version 1 (memories-only) and version 2 (profile + memories) bundles, merge memories by identifier without deleting local entries, restore a profile directly when none exists locally, and ask the user whether to keep local, overwrite, or merge when a local profile already exists.
- **FR-015**: Agents MUST be instructed to load the local structured profile (when present) as baseline context before selectively recalling topic-relevant entries from learned memories.
- **FR-016**: Onboarding and memory operations MUST refuse to store credentials, API keys, passwords, or secrets, and MUST never copy private profile or memory contents into version-controlled files.

### Key Entities

- **Onboarding Schema**: Version-controlled, domain-specific definition of requiredness, schema version, target audience, prerequisites, checklist acknowledgments, and typed profile fields for an SOP workflow.
- **Local User Profile**: Private, machine-local structured record storing onboarding completion state, completed schema version, completion timestamp, user role, preferences, and answers to domain profile fields.
- **Learned Memory Entry**: Private, machine-local record of a single concise preference, decision, convention, context note, or fact, with optional category and source metadata.
- **Portable Memory Bundle**: Self-contained export/import file (version 2) carrying both the local user profile and learned memory entries for safe transfer between machines or clones.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of SOP-based workflows with required onboarding block non-exempt workflow agents and commands until onboarding is completed or an equivalent completed profile is imported, while onboarding and memory commands remain usable.
- **SC-002**: 100% of SOP-based workflows with optional onboarding (`required: false`) allow immediate use of all agents and commands without blocking while still providing the complete onboarding flow.
- **SC-003**: 100% of non-SOP workflows remain unaffected (0 onboarding files installed and 0 onboarding gates injected).
- **SC-004**: When an onboarding schema advances to a higher version, 100% of previously saved compatible profile answers are preserved during the update flow, and users are only asked for newly added or missing required fields.
- **SC-005**: Exporting and importing a version 2 bundle on a fresh local copy restores 100% of profile fields, onboarding completion status, and learned memory entries without data loss, and importing a version 1 bundle preserves 100% of existing local entries.
- **SC-006**: All automated validation, installation, sync-gating, and packaging checks pass with zero regressions.

## Assumptions

- Built-in onboarding skill (`workflow-onboarding`) and command (`/onboard`) names are reserved globally (consistent with `workflow-memory`/`memory` and `workflow-enhance`/`enhance`) so adding a blueprint later never causes a name collision.
- The local profile lives inside the existing ignored `.awd-builder/memory/` directory, so existing ignore rules automatically protect it from accidental commits.
- Only `/onboard` and `/memory` are exempt from the blocking onboarding check in required mode; workflow enhancement (`/enhance`) remains gated until onboarding completes.
- Deterministic script-based onboarding gating is out of scope for this iteration; enforcement relies on the injected pre-execution policy and sync-time onboarding gate check.
- Updating `onboarding.yaml` automatically only when the incoming `schema_version` is strictly higher provides safe evolution without clobbering manual edits at the same version.
