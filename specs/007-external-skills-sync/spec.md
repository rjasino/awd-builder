# Feature Specification: External Skills Sync & Builder Skills Registry

**Feature Branch**: `[007-external-skills-sync]`

**Created**: 2026-12-25

**Completed**: 2027-01-02

**Status**: Complete

**Input**: User description: "Read skills-sync-plan.md and generate the specs"

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Reinstall Missing External Skills During Sync (Priority: P1)

A workflow owner accidentally deletes a harness folder (such as `.agents/`, `.claude/`, or `.cursor/`) or removes an installed helper skill. When they run the sync action, the tool reads the declared external skills from the workflow plan and restores every missing external skill into every configured harness target without needing to re-run initial scaffolding.

**Why this priority**: This is the primary problem driving the feature: users need a single, repeatable command to restore deleted external skills across all configured harnesses from their workflow plan.

**Independent Test**: Remove an external skill folder from one or more configured harness directories, run sync, and verify that only the missing external skills are reinstalled across all configured harness targets while existing skills are left untouched.

**Acceptance Scenarios**:

1. **Given** a workflow plan lists external skills and one or more configured harness directories are missing those skills, **When** the user runs sync, **Then** the missing external skills are installed into every configured harness target directory (deduplicating shared directories so a shared location is populated only once).
2. **Given** all declared external skills are already present in every configured harness target directory, **When** the user runs sync, **Then** existing skills are kept as-is and no external download is performed.
3. **Given** a workflow plan has an external skill that matches an explicit sync exclusion rule, **When** the user runs sync, **Then** that excluded external skill is not installed.
4. **Given** the user runs sync in dry-run mode with missing external skills, **When** sync completes, **Then** it reports which skills would be kept and which would be installed, without downloading or modifying any files.
5. **Given** a workflow is newly initialized from the default template or any preset template, **When** the user inspects the generated workflow plan, **Then** the default external helper skills are explicitly listed in the plan.

---

### User Story 2 - Uninstall Removed External Skills Safely (Priority: P2)

A workflow owner removes an external skill from the workflow plan's external skills list (or adds it to the explicit sync exclusion list) and runs sync. The tool removes only the copies that it previously installed and tracked, while never deleting unmanaged skills that the user placed manually.

**Why this priority**: Keeping harness folders clean and in sync with the workflow plan requires both adding missing entries and removing entries that are no longer declared, without risking user data loss.

**Independent Test**: Install an external skill through sync or scaffolding, place a separate unmanaged skill directory alongside it, remove the declared external skill from the workflow plan, run sync, and verify that the tracked skill is removed while the unmanaged skill remains intact.

**Acceptance Scenarios**:

1. **Given** an external skill was previously installed and tracked by the tool, **When** the user removes it from the workflow plan's external skills list and runs sync, **Then** the tool removes the tracked copy from every managed target directory and updates its ownership record.
2. **Given** an external skill was previously installed and tracked by the tool, **When** the user adds it to the explicit sync exclusion list and runs sync, **Then** the tool removes the tracked copy from every managed target directory.
3. **Given** a pre-existing or manually placed skill directory is not recorded as installed by the tool, **When** the user removes that skill name from the workflow plan and runs sync, **Then** the tool leaves the unmanaged directory untouched.
4. **Given** the user runs sync in dry-run mode after removing a tracked external skill from the plan, **When** sync completes, **Then** it reports which tracked paths would be removed without deleting any files or updating the ownership record.

---

### User Story 3 - Graceful Degradation When Offline During Sync (Priority: P3)

A workflow owner runs sync in an offline environment or on a machine where the external package installer is unavailable. Instead of failing the entire sync, the tool emits a clear warning about the external skills that could not be fetched and finishes syncing all canonical workflow files.

**Why this priority**: Users should never be blocked from syncing their local workflow agents, skills, and commands simply because of a temporary network outage or missing external installer.

**Independent Test**: Simulate an unavailable external installer or failed external download during sync and verify that sync prints a warning, completes syncing canonical workflow files, and returns a successful outcome.

**Acceptance Scenarios**:

1. **Given** the external skill installer is unavailable on the user's machine and a declared external skill is missing, **When** the user runs sync, **Then** the tool emits a warning explaining the issue and finishes syncing canonical workflow files.
2. **Given** downloading a missing external skill fails (for example, due to being offline), **When** the user runs sync, **Then** the tool emits a warning and finishes syncing canonical workflow files without leaving partial records of uninstalled skills.
3. **Given** the user runs initial scaffolding when a required external skill is missing and the external installer is unavailable or fails, **When** scaffolding runs, **Then** scaffolding fails with an actionable error because those skills are needed to generate workflow components.

---

### User Story 4 - Maintainable Custom Builder Skills Registry (Priority: P4)

A maintainer of the tool wants to add future custom builder skills (alongside the existing evaluation-creation helper) without editing multiple scattered lists and copy routines. All custom builder skills are registered in a single authoritative list that drives default route exclusions, canonical installation during scaffolding, and packaging verification.

**Why this priority**: Centralizing custom builder skills reduces maintenance overhead and prevents future drift as the tool grows, while keeping existing behavior for the evaluation-creation skill and runtime built-in skills completely unchanged.

**Independent Test**: Verify that the single registry drives default exclusions, scaffolding installation into the canonical skills folder, and packaging verification, with no behavioral regression for existing custom builder or runtime built-in skills.

**Acceptance Scenarios**:

1. **Given** a custom builder skill is listed in the central registry, **When** scaffolding runs, **Then** missing files for that skill are copied into the canonical skills folder while existing customized files are preserved.
2. **Given** a custom builder skill is listed in the central registry, **When** default route exclusions are computed for syncing and evaluations, **Then** that skill is excluded by default without repeating its name in separate lists.
3. **Given** runtime built-in skills and commands (workflow memory, workflow enhance, and workflow trace), **When** scaffolding or syncing runs, **Then** their canonical placement and syncing behavior remain unchanged.

---

### Edge Cases

- Multiple configured harnesses share the same skills directory (for example, harnesses that converge on a shared `.agents/skills` folder): the external skill is installed once into that shared directory rather than redundantly downloaded multiple times.
- The configured generator harness uses a different skills directory than its general harness target directory: both target locations receive the external skill when needed.
- A harness is removed from the workflow plan while its external skill directory is still tracked in the ownership record: running sync removes the orphaned tracked copy from that harness directory and keeps the copies in remaining configured harnesses.
- A declared external skill path resolves to a symlink or escapes the project root: the tool refuses to install into or delete that path and reports a clear error.
- An existing workflow plan omits the external skills section entirely: the tool falls back to the built-in default external skills list without breaking backward compatibility; setting the list explicitly to empty disables external skill installation.
- An application plan (without workflow external skills or a generator) is synced: external skill synchronization is skipped cleanly.
- Running sync repeatedly with an unchanged workflow plan and all declared external skills present: produces no file changes and no external downloads.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: All workflow plan templates—the general template and every preset template—MUST explicitly declare the default external skills list and state that both scaffolding and syncing manage installing and removing them.
- **FR-002**: Workflow plans that omit the external skills section MUST continue to use the built-in default external skills list, while an explicitly empty list MUST disable external skill installation (and uninstall previously tracked external skills on sync).
- **FR-003**: During sync, the system MUST resolve the unique set of skill target directories across every configured harness in the workflow plan, plus the generator's skill directory when it differs from the harness directories.
- **FR-004**: During both scaffolding and syncing, the system MUST install any missing declared external skill (unless excluded by an explicit sync exclusion rule) into every resolved target directory, fetching each missing skill at most once per run and copying it to any additional missing target directories.
- **FR-005**: The system MUST maintain a dedicated ownership record for external skills installed by the tool, separate from the canonical sync output manifest, mapping each installed skill name to the relative project paths it manages.
- **FR-006**: When an external skill is removed from the workflow plan's external skills list, matches an explicit sync exclusion rule, or belongs to a target directory no longer configured, sync MUST remove only the paths recorded in the ownership record and update the record accordingly.
- **FR-007**: The system MUST NOT delete pre-existing or user-managed skill directories that are not recorded in the external skills ownership record.
- **FR-008**: Before creating or deleting any external skill target path, the system MUST validate that the path stays within the project directory and does not traverse symlinks.
- **FR-009**: In dry-run mode, sync and scaffolding MUST report planned external skill keeps, installs, and removals without downloading, writing, deleting, or updating the ownership record.
- **FR-010**: During sync, if the external skill installer is unavailable or an external skill download fails, the system MUST emit a clear warning and continue syncing canonical workflow files without recording failed installs in the ownership record.
- **FR-011**: During scaffolding, if the external skill installer is unavailable or an external skill download fails, the system MUST stop with an actionable error message because those skills are required to generate workflow components.
- **FR-012**: Application plans that do not define workflow external skills MUST skip external skill synchronization cleanly.
- **FR-013**: Custom builder skills MUST be driven by a single central registry that determines default route exclusions, scaffolding installation into the canonical skills folder (preserving existing files), and packaging checks.
- **FR-014**: Existing custom builder skill injection during evaluation generation and all runtime built-in skills and commands (memory, enhance, trace) MUST preserve their existing canonical location and behavior unchanged.
- **FR-015**: Re-running sync with an unchanged plan and already-present external skills MUST be idempotent, performing no downloads and leaving files unchanged.

### Key Entities

- **External Skill Declaration**: An entry in a workflow plan identifying a source repository and a skill name to be kept installed across configured harnesses.
- **External Skills Ownership Record**: A project-local record tracking which external skill directories were installed and are owned by the tool, so future sync runs can safely uninstall removed or excluded entries without affecting user files.
- **Target Skills Directory**: A deduplicated project-relative directory where one or more configured harnesses (or the generator) discover installed skills.
- **Custom Builder Skill Registry**: A single authoritative list of tool-bundled helper skills that are copied into the canonical skills directory during scaffolding, excluded from harness syncing and routing evaluations by default, and verified as packaged resources.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Deleting any harness skills folder and running sync restores 100% of declared, non-excluded external skills across all configured harness targets in a single command.
- **SC-002**: Removing a declared external skill from the workflow plan and running sync removes 100% of its tool-tracked copies and 0% of unmanaged user skill directories.
- **SC-003**: When the external installer is unavailable or fails during sync, 100% of canonical workflow files still finish syncing successfully with a visible warning.
- **SC-004**: Running sync with all declared external skills already installed triggers 0 external downloads and makes 0 filesystem changes.
- **SC-005**: When multiple configured harnesses share a target skills directory, each missing external skill is downloaded at most once per sync or scaffold run.
- **SC-006**: 100% of workflow plan templates (default and all presets) explicitly list the default external skills upon project initialization.
- **SC-007**: Adding a new custom builder skill requires registering it in exactly 1 central list (plus adding its bundled content), rather than editing multiple separate lists and copy blocks.

## Assumptions

- External skills continue to be installed using the existing third-party skill installer mechanism and remain excluded from routing evaluations and canonical harness syncing by default.
- The external skills ownership record is separate from the canonical sync output manifest so existing manifest schemas and version compatibility remain untouched.
- Pre-existing external skill directories present before this feature is adopted are intentionally treated as unmanaged and will not be automatically deleted until installed by the tool.
- Strict failure behavior on missing external skills is preserved during initial scaffolding, while sync prioritizes completing canonical file synchronization with warnings.
