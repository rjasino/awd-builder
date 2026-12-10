# Feature Specification: Multi-Format SOP Ingestion and Blueprint Sync

**Feature Branch**: `003-sop-ingest-blueprint-sync`  
**Created**: 2026-12-05  
**Completed**: 2026-12-05  
**Status**: Complete  
**Input**: User description: "Smooth out the Layer 1 (SOP) to Layer 2 (Blueprint) transition so domain experts can supply existing standard operating procedure documents (text, Word documents, PDFs, or images), keep domain truth separate from structural blueprint definitions, persist clarifications back to the SOP layer, and reconcile SOP updates into reviewable blueprint diffs."

## User Scenarios & Testing _(mandatory)_

### User Story 1 - Ingest Existing Multi-Format SOP Documents (Priority: P1)

A domain expert already has their standard operating procedure documented in existing files—such as Markdown or plain text, word-processing documents, PDFs, or process flowchart images—or across multiple complementary files (for example, a policy document plus a diagram). They provide those existing SOP documents directly to `awd-builder` to propose a structured workflow blueprint without manually retyping or converting them into a special format first. If the selected AI generator cannot inspect a visual or binary format, the tool reports that limitation clearly instead of silently skipping the document.

**Why this priority**: Real-world domain experts rarely start from a blank Markdown file; accepting their existing SOP artifacts removes the biggest adoption barrier between Layer 1 (domain SOP) and Layer 2 (workflow blueprint).

**Independent Test**: Can be fully tested by supplying text, word-processing, PDF, and image SOP inputs (single and multi-file) and verifying that text content is extracted or referenced appropriately, unsupported generator capabilities are flagged, and a proposed workflow blueprint is produced without modifying the original binary documents.

**Acceptance Scenarios**:

1. **Given** an existing SOP in Markdown, plain text, or a word-processing document, **When** the domain expert provides it as input, **Then** the tool reads its process content and proposes a workflow blueprint without requiring manual re-entry.
2. **Given** an SOP consisting of multiple files (such as a policy document and a flowchart image or PDF), **When** the expert supplies all of them together, **Then** the tool incorporates every provided source into the blueprint analysis and records all source references.
3. **Given** a binary or image SOP paired with a generator that lacks capability to inspect that format, **When** blueprint generation runs, **Then** the tool warns the user explicitly about the limitation rather than silently ignoring the file.

---

### User Story 2 - Keep Domain SOP Separate from Structural Blueprint and Persist Clarifications (Priority: P1)

The tool maintains a clear separation between Layer 1 (the domain expert's SOP documents and clarifications) and Layer 2 (the structural workflow blueprint describing agents, skills, commands, deterministic checks, approval gates, and step mappings). When the tool asks clarification questions for missing or ambiguous policies, the author's answers are persisted back into Layer 1—either directly into an editable text/Markdown SOP or into a companion clarifications document alongside read-only binary sources—so the original PDF, document, or image is never mutated and domain truth stays in one place.

**Why this priority**: Separating domain truth from structural architecture prevents drift between what the business SOP says and what the workflow blueprint implements.

**Independent Test**: Can be fully tested by resolving open clarification questions on both an editable Markdown SOP and a read-only PDF/image SOP, verifying that answers are written to the editable SOP or a companion clarifications file respectively, that original binary files remain byte-for-byte unchanged, and that the blueprint references the Layer 1 sources cleanly without duplicating full SOP prose.

**Acceptance Scenarios**:

1. **Given** an editable Markdown SOP with unresolved policy questions, **When** the author answers those questions during review, **Then** the answers are persisted in the Layer 1 SOP layer and cleared from the open-questions list.
2. **Given** a read-only binary SOP (such as a PDF or image) with unresolved policy questions, **When** the author answers those questions, **Then** the answers are saved to a companion clarifications document linked as a Layer 1 source without altering the original binary file.
3. **Given** an existing workflow built with the previous `workflow-plan` format, **When** the maintainer continues working on it, **Then** it remains valid and supported alongside the dedicated blueprint artifact name.

---

### User Story 3 - Reconcile SOP Updates into Reviewable Blueprint Diffs (Priority: P2)

When a domain expert updates one of their Layer 1 SOP documents (or adds a new addendum document) after a workflow blueprint already exists, the tool detects which SOP sources changed, proposes an updated Layer 2 blueprint that preserves stable step identifiers and existing manual structural customizations where still valid, displays a clear diff of the proposed blueprint changes, and requires human review and acceptance before the updated blueprint drives Layer 3 runnable component regeneration.

**Why this priority**: SOPs evolve continuously; without change detection and diff-based reconciliation, updating an SOP forces authors to either regenerate from scratch or manually hunt for which blueprint pieces are affected.

**Independent Test**: Can be fully tested by modifying a tracked Layer 1 SOP file, running blueprint reconciliation, verifying that the tool detects the changed source, displays a proposed blueprint diff without silently overwriting existing structural edits, and resets approval status until the author accepts the changes.

**Acceptance Scenarios**:

1. **Given** an approved blueprint linked to tracked Layer 1 SOP sources, **When** one of the SOP files is modified and reconciliation runs, **Then** the tool identifies the modified source and proposes an updated blueprint diff for review.
2. **Given** a blueprint where a maintainer has customized component mappings or descriptions, **When** an SOP update triggers blueprint reconciliation, **Then** the tool shows the proposed changes and does not silently overwrite the blueprint without author review.
3. **Given** a proposed blueprint update from an SOP change, **When** it has not yet been accepted by the author, **Then** downstream backend generation remains blocked until the updated blueprint is approved.

---

### Edge Cases

- What happens when a user provides a corrupt, empty, or unreadable SOP document? The tool fails with an actionable error naming the unreadable file and does not produce a partial blueprint.
- What happens when a user provides a path to an SOP file outside the project workspace or using an unsafe path? The tool handles or rejects unsafe relative references according to workspace path safety rules.
- What happens when none of the tracked SOP sources have changed since the last blueprint generation? The tool reports that the blueprint is already up to date with the SOP sources and makes no unnecessary changes.
- What happens when an existing workflow uses the legacy plan filename without a separate blueprint file? The tool continues to load, validate, and run it seamlessly without requiring forced migration.

## Requirements _(mandatory)_

### Functional Requirements

- **FR-001**: System MUST accept existing SOP documents in plain text, Markdown, word-processing document format, PDF, and common image formats as Layer 1 inputs for blueprint generation.
- **FR-002**: System MUST support supplying multiple SOP source files together (for example, a primary policy document paired with a diagram or addendum) in a single blueprint generation or update run.
- **FR-003**: System MUST extract readable text from text and word-processing SOP documents directly without requiring external document-conversion services, and MUST pass or reference visual/binary SOPs appropriately for multimodal inspection.
- **FR-004**: System MUST detect and report when the selected generator lacks capability to inspect a supplied binary or image SOP format, rather than silently omitting that source.
- **FR-005**: System MUST track Layer 1 SOP source references and content fingerprints inside the Layer 2 blueprint without requiring full SOP prose to be duplicated inside the structural blueprint.
- **FR-006**: When policy clarifications are answered during blueprint review, the system MUST persist those answers back to Layer 1—appending to an editable text/Markdown SOP or writing a companion clarifications document for read-only binary SOPs—and MUST NOT mutate binary SOP files.
- **FR-007**: System MUST support the dedicated blueprint artifact while remaining backward-compatible with existing `workflow-plan` files and manually authored component-only workflows.
- **FR-008**: System MUST detect when any tracked Layer 1 SOP source has been modified or added since the last blueprint generation.
- **FR-009**: When SOP sources change, the system MUST generate a proposed blueprint update that preserves stable step identifiers and existing structural customizations where valid, present a reviewable diff, and require explicit author acceptance before downstream backend generation can proceed.
- **FR-010**: System MUST validate all SOP source paths so unsafe or escaping paths cannot be recorded or read outside permitted boundaries.

### Key Entities _(include if feature involves data)_

- **SOP Source Reference**: A tracked Layer 1 input artifact representing a domain SOP file (text, document, PDF, image, or companion clarifications file) with its safe relative path, media category, and content fingerprint.
- **Clarification Record**: A resolved question-and-answer pair captured during SOP review and persisted in Layer 1 (either inside an editable SOP document or in a companion clarifications file).
- **Workflow Blueprint**: The Layer 2 structural plan (supporting both the dedicated blueprint file and the backward-compatible workflow plan file) holding component architecture, step-to-component mappings, approval state, and tracked SOP source references.
- **Blueprint Diff Proposal**: A human-reviewable comparison between the current Layer 2 blueprint and the proposed structural update resulting from Layer 1 SOP changes.

## Success Criteria _(mandatory)_

### Measurable Outcomes

- **SC-001**: Domain experts can generate a valid, reviewable workflow blueprint directly from an existing text, word-processing, PDF, or image SOP (or combination thereof) in a single workflow step without manually converting the document to Markdown first.
- **SC-002**: 100% of answered clarification questions are persisted in Layer 1 without modifying original binary SOP files (0 bytes altered on source PDFs, word-processing files, or images).
- **SC-003**: When a tracked Layer 1 SOP changes, the tool detects the change 100% of the time and presents a reviewable blueprint diff while gating downstream generation until the updated blueprint is approved.
- **SC-004**: 100% of existing manually authored and SOP-first `workflow-plan` projects continue to validate and run without requiring manual migration.

## Assumptions

- **Multimodal inspection**: Visual/binary SOP formats (PDFs and flowchart images) rely on the user's configured AI generator supporting file or image inspection; when a text-only generator is chosen, the tool reports the limitation clearly.
- **No heavy document-parsing runtime dependencies**: Text extraction for standard text and word-processing formats relies on built-in capabilities without adding large third-party binary dependencies.
- **Layer 3 unchanged**: Downstream generation from an approved Layer 2 blueprint to `.awd-builder/canonical/` and target harnesses (Layer 3) continues to use the existing customization-protected generation and capability-reporting pipeline.
