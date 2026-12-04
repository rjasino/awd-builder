# Feature Specification: SOP-First Workflow Builder

**Feature Branch**: `002-sop-first-workflow-builder`  
**Created**: 2026-12-04  
**Completed**: 2026-12-04
**Status**: Complete  
**Input**: User description: "read @[specs/002-sop-first-workflow-builder/specify-input.md]"

## User Scenarios & Testing _(mandatory)_

### User Story 1 - Author and Review Workflow Blueprint from an SOP (Priority: P1)

A domain expert describes a standard operating procedure (SOP) in their own plain domain language without needing to know agent-building terminology or decide upfront how many agents, skills, commands, deterministic checks, or approval gates to create. The tool analyzes the described process—capturing triggers, actors, steps, inputs, decisions, outputs, fixed rules, exceptions, approval points, and examples—and asks targeted follow-up questions whenever policy, thresholds, approval authority, or evidence requirements are missing or ambiguous. It then presents a readable workflow blueprint showing each step's responsibility, required context, expected output, exception path, human checkpoint, proposed workflow piece(s), and a brief rationale for each mapping. The domain expert reviews, edits, accepts, or rejects the steps and proposed mappings before any backend components are generated.

**Why this priority**: This is the core value proposition of the feature—enabling domain experts in any field (not just software engineering) to turn an SOP into a structured, human-governed workflow design without technical authoring barriers or guessed policies.

**Independent Test**: Can be fully tested by providing a plain-language non-software SOP (including at least one ambiguous rule or missing approval role), answering the tool's clarification questions, reviewing and modifying the resulting blueprint, and verifying that no backend files are generated until the blueprint is accepted.

**Acceptance Scenarios**:

1. **Given** an operations or research SOP written in domain language, **When** an author uses the guided authoring path, **Then** the tool proposes a readable step-by-step blueprint and relevant workflow pieces with mapping rationales without requiring the author to name agents, skills, or commands.
2. **Given** an SOP with an ambiguous eligibility rule or missing approval authority, **When** the tool analyzes that step, **Then** it asks the author a targeted clarification question and does not invent a threshold, invent an approver, or proceed as if the policy were known.
3. **Given** a proposed workflow blueprint, **When** the author rejects or edits a step or changes a proposed piece mapping, **Then** the accepted blueprint reflects those edits and serves as the sole basis for subsequent backend generation.

---

### User Story 2 - Generate Traceable Backend Components and Preserve Manual Authoring (Priority: P1)

Once the domain expert accepts the workflow blueprint, the tool generates or updates the canonical, version-controlled workflow source and its corresponding backend components (such as entry points/commands, agents, skills, deterministic scripts/checks, approval gates, and evaluations), linking every generated component back to the SOP step(s) it implements. Maintainers can continue using the existing manual authoring path as an advanced mode to create or customize backend components directly on the same canonical source. When the SOP changes and regeneration runs later, the tool displays proposed changes and protects user-authored customizations from silent overwriting.

**Why this priority**: Without traceable generation, canonical persistence, and safe coexistence with manual customization, guided authoring would either lock out power users or lose domain edits on regeneration.

**Independent Test**: Can be fully tested by generating backend components from an accepted blueprint, verifying each component traces to its source SOP step(s), manually customizing a generated component, modifying the SOP, regenerating, and verifying that proposed changes are shown without silently overwriting the manual customization; and separately opening an existing manually authored workflow in advanced mode and publishing it without conversion.

**Acceptance Scenarios**:

1. **Given** an accepted workflow blueprint, **When** backend generation runs, **Then** the canonical workflow source and relevant backend components are created or updated, and every generated component identifies the SOP step(s) it implements.
2. **Given** an existing manually built workflow, **When** its maintainer uses the advanced authoring path, **Then** the maintainer can continue creating and customizing backend pieces and publishing from the canonical source without converting the workflow into a separate system.
3. **Given** a generated backend component that a maintainer has manually customized, **When** the SOP changes and regeneration is repeated, **Then** the tool shows the proposed change and does not silently overwrite the user-authored customization.

---

### User Story 3 - Switch Supported Harnesses with Honest Capability Reporting (Priority: P2)

An author or maintainer selects or switches one or more deliberately supported AI provider harnesses in the workflow configuration and regenerates target-specific artifacts from the same canonical workflow source. Switching harnesses does not require re-entering the SOP or recreating established domain knowledge, approval policies, examples, or evaluations. Before publication, each harness adapter clearly reports material capability differences—such as whether an approval gate or deterministic rule is natively enforced, represented only through instructions (prompt-only), or unsupported—so operators know where human oversight is required.

**Why this priority**: Workflows must remain portable across evolving AI provider environments without losing domain knowledge or misleading operators about enforcement guarantees.

**Independent Test**: Can be fully tested by taking a reviewed, version-controlled workflow targeting one supported harness, switching the configuration to a second supported harness, regenerating target artifacts, and verifying that the canonical SOP, knowledge, approvals, and evaluations remain intact while any weaker or unsupported capabilities are explicitly reported.

**Acceptance Scenarios**:

1. **Given** a reviewed, version-controlled workflow targeting one supported harness, **When** the author selects another deliberately supported harness and regenerates outputs, **Then** the SOP, domain knowledge, approval policy, examples, and evaluation definitions remain intact without reauthoring, and target-specific artifacts are produced.
2. **Given** an approval gate or deterministic check mapped to a harness that can only represent it through instructions or does not support it natively, **When** the workflow is prepared for publication, **Then** the tool clearly identifies that limitation and does not label prompt-only enforcement as natively enforced.

---

### User Story 4 - Evaluate Workflow Behavior Against Domain Examples (Priority: P2)

The team defines representative successful, edge, and negative domain examples and stores them alongside the version-controlled workflow source. When evaluating the workflow, the tool checks whether the workflow followed the SOP, respected approval gates, surfaced missing information rather than guessing, and produced expected outcomes—not merely whether a particular backend component was selected. The team records run outcomes and uses them to refine the SOP and canonical workflow over time.

**Why this priority**: Domain experts need confidence that a generated workflow behaves reliably on real-world normal and exceptional cases before and after SOP revisions.

**Independent Test**: Can be fully tested by attaching normal, edge, and negative domain examples to a workflow, running evaluation, and verifying that results report SOP adherence, gate behavior, missing-information escalation, and outcome accuracy, and that run records persist with the workflow.

**Acceptance Scenarios**:

1. **Given** domain examples covering normal, edge, and negative cases, **When** an author evaluates the workflow, **Then** evaluation results report whether the workflow followed the SOP, respected approval gates, surfaced missing information, and produced expected outcomes.
2. **Given** completed evaluation runs, **When** the team reviews outcomes and updates the SOP, **Then** evaluation definitions and run records remain associated with the version-controlled workflow source.

---

### Edge Cases

- What happens when an SOP contains conflicting rules, undefined thresholds, or missing approval authority? The tool pauses blueprint finalization for those gaps, asks targeted clarification questions, and refuses to invent policy or proceed as if the policy were known.
- What happens when a single SOP step requires multiple workflow pieces (for example, an agent for judgment, a deterministic check for a fixed rule, and an approval gate), when multiple steps share a single piece, or when a step requires no AI agent at all? The blueprint and mapping support one-to-many, many-to-one, and agentless deterministic or human-only steps.
- What happens when an author attempts to trigger backend generation before reviewing the blueprint? Generation is withheld until the author has reviewed and accepted the blueprint.
- What happens when a maintainer manually edits a generated component and later regenerates after an SOP update? The tool surfaces the proposed changes and preserves the manual customization rather than silently overwriting it.
- What happens when a target harness lacks native enforcement for an approval gate or deterministic check? The adapter reports the gap explicitly before publication and never presents instruction-based behavior as enforced control.
- What happens when a workflow author describes a process from a non-software domain (such as healthcare triage, procurement, compliance review, or customer operations)? All prompts, blueprints, examples, and required fields remain domain-agnostic without assuming software engineering concepts.

## Requirements _(mandatory)_

### Functional Requirements

- **FR-001**: System MUST provide an SOP-first authoring path that accepts process descriptions in plain domain language without requiring the author to design or name backend components first.
- **FR-002**: The SOP-first authoring path MUST capture triggers, actors, process steps, inputs, decisions, outputs, exact rules, exceptions, approval points, and examples when relevant to the described process.
- **FR-003**: System MUST ask targeted clarification questions when the SOP is ambiguous, conflicting, incomplete, or missing a policy detail needed to define behavior, and MUST NOT invent policy, thresholds, approval authority, or evidence requirements.
- **FR-004**: Before generating backend components, the tool MUST present an editable, domain-readable workflow blueprint and explain the proposed mapping from SOP needs to workflow pieces (entry point/command, agent, skill, deterministic script/check, approval gate, and evaluation/run record).
- **FR-005**: The blueprint mapping MUST support multiple pieces for a single step, reused pieces across multiple steps, and steps that do not require an AI agent; the author MUST be able to accept, reject, or modify any proposed mapping.
- **FR-006**: The human author MUST remain the source of truth for the SOP, rules, roles, and approval policy; AI-proposed content MUST be reviewable and MUST NOT imply that a required human decision or approval has occurred.
- **FR-007**: Upon blueprint acceptance, the guided path MUST generate or update the canonical workflow source and the relevant backend components supported by `awd-builder`.
- **FR-008**: Existing manual authoring and customization of backend workflow pieces MUST remain available as an advanced path and MUST interoperate with workflows created through the SOP-first path on the same canonical source without requiring conversion to a separate authoring model.
- **FR-009**: The canonical workflow source MUST be suitable for version control and MUST preserve domain knowledge, SOP structure, and workflow intent independently of any single AI provider harness.
- **FR-010**: Changing the selected harness(es) MUST allow target-specific artifacts to be regenerated from the canonical source without requiring the author to re-enter the SOP or recreate domain knowledge, approvals, or evaluations.
- **FR-011**: Harness-specific adapters MUST report material capability differences before publication—explicitly distinguishing whether approval gates and deterministic checks are natively enforced, instruction-based (prompt-only), unsupported, or otherwise weaker—and MUST NOT imply equivalent execution guarantees where they do not exist.
- **FR-012**: Generated backend components MUST be traceable to the source SOP step(s) they implement; regeneration after SOP changes MUST identify proposed changes and MUST NOT silently discard manual customizations or user-authored knowledge.
- **FR-013**: The workflow MUST support evaluation against domain-provided examples—including successful, edge, and negative cases—checking SOP adherence, gate behavior, missing-information escalation, and expected outcomes, and MUST retain evaluation definitions and run records with the version-controlled workflow source.
- **FR-014**: The guided authoring experience, blueprint presentation, and required workflow structures MUST remain domain-agnostic and MUST NOT assume software engineering, application development, or any specific business function.

### Key Entities _(include if feature involves data)_

- **SOP Brief**: The domain-language process description capturing triggers, actors, ordered or conditional steps, inputs, decisions, outputs, fixed rules, exceptions, approval points, and illustrative examples.
- **Workflow Blueprint**: A readable, editable design artifact produced from the SOP brief that details each step's responsibility, required context, expected output, exception path, human checkpoint, proposed workflow piece(s), and mapping rationale.
- **Canonical Workflow Source**: The version-controlled, harness-independent representation of the workflow holding the SOP linkage, domain knowledge, component definitions, approval policies, and evaluation suite.
- **Workflow Piece**: A backend building block—entry point/command, agent, skill, deterministic script/check, approval gate, or evaluation—linked to one or more SOP steps.
- **Harness Capability Report**: A pre-publication summary produced per target harness detailing how each workflow control is realized (natively enforced, instruction-based, or unsupported) and highlighting any capability gaps.
- **Evaluation Suite and Run Record**: Version-controlled normal, edge, and negative domain test cases with expected outcomes and recorded execution results used to validate SOP compliance and guide revisions.

## Success Criteria _(mandatory)_

### Measurable Outcomes

- **SC-001**: In usability evaluation with five domain experts, at least four can create and review a first workflow blueprint for a non-software SOP without writing configuration markup or manually choosing backend pieces.
- **SC-002**: 100% of generated backend pieces in evaluated workflows identify the reviewed SOP step or steps they implement.
- **SC-003**: Switching between two deliberately supported harnesses preserves 100% of the canonical SOP, domain knowledge, approval policy, examples, and evaluation definitions without reauthoring them.
- **SC-004**: 100% of unsupported or weaker target capabilities identified by a harness adapter are reported before publication, and zero prompt-only approvals are labeled as enforced approvals.
- **SC-005**: An existing manually authored workflow can continue through the advanced path and publish from the canonical source without requiring conversion to a separate authoring model.
- **SC-006**: Outcome evaluation reports results for normal, edge, and negative cases against domain-provided expectations, including approval gate behavior and missing-information escalation quality.

## Assumptions

- **Existing interface**: The guided authoring experience can use the existing product interface unless planning identifies a specific usability gap; a separate new graphical application is not a prerequisite.
- **External execution**: AI provider harnesses are external execution environments; `awd-builder` designs, assembles, and adapts workflows for them rather than building a new AI runtime.
- **Non-identical enforcement**: Cross-harness portability means preserving intent and regenerating target artifacts from one canonical source, not guaranteeing identical runtime enforcement where a target harness lacks native support.
- **Human governance**: During workflow design and generation, the tool never autonomously approves domain policy or performs consequential domain actions.
- **Backward compatibility**: Existing manually authored workflows remain valid and editable through the advanced path.
