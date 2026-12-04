# Spec Kit Specify Input: SOP-First Workflow Builder

Use this full brief as the input to `/speckit.specify`. The **Feature request** is the concise product description; the remaining sections provide roles, behavior, constraints, and acceptance context.

## Feature request

Improve awd-builder so a domain expert can describe a standard operating procedure (SOP) in their own language and have the tool propose a runnable, version-controlled agentic workflow from it. The expert should not need to first decide how many agents, skills, slash commands, scripts, or gates to create. awd-builder should analyze the described process, ask about missing or ambiguous details, explain how SOP needs map to workflow pieces, and let the expert review and revise that blueprint before generating its backend components.

The core mapping is a design guide:

| SOP need | Possible workflow piece |
| --- | --- |
| A person or event starts a process | Command or other supported harness entry point |
| Work needs context-dependent interpretation or judgment | Agent |
| A repeatable procedure or body of expertise is needed | Skill |
| A rule must always be applied the same way | Deterministic script or check |
| A person must decide before work continues | Approval gate |
| The team needs to learn from results | Run record and outcome evaluation |

This mapping is not one-to-one: a step may need multiple pieces, and a workflow may not need every piece. The domain expert remains the process owner and orchestrator. AI can interpret, prepare, and carry out bounded work; deterministic controls enforce exact rules; people retain decisions and approvals for consequential or uncertain actions.

Keep the existing manual workflow-building path as an advanced way to create and customize agents, skills, commands, scripts, gates, and evaluations. Both guided and advanced authoring must produce or update the same canonical, version-controlled workflow source so users can inspect, customize, evaluate, and publish it consistently.

AI provider harnesses (CLI, IDE, or provider app) are execution environments. awd-builder is the tool for designing and assembling the workflow blueprint and adapting it to deliberately supported harnesses. A user must be able to change the selected harness in the workflow configuration and regenerate target files without losing the SOP, established domain knowledge, approvals, examples, or evaluations. Harness-specific limitations must be reported; portability must not be presented as identical enforcement or behavior where a target lacks the capability.

## User roles and context

- **Domain expert / workflow author:** knows the SOP, policies, examples, exceptions, and accountable roles; may not know agent-building terminology.
- **Advanced workflow builder / maintainer:** can directly compose or customize backend pieces and publish the workflow to supported harnesses.
- **Workflow operator:** invokes the published workflow in an AI provider harness and reviews or approves its outputs as the SOP requires.

The feature should make the guided path understandable to non-software domains while keeping the advanced path efficient for current awd-builder users. Do not assume the workflow is for building an application or writing software.

## Expected user journey

1. The author starts from an SOP, a plain-language description, or a domain-specific workflow brief.
2. awd-builder captures the trigger, actors, steps, inputs, decisions, outputs, fixed rules, exceptions, approvals, and examples. It asks targeted follow-up questions instead of guessing missing policy.
3. awd-builder presents a readable workflow blueprint. For each step, it shows the proposed responsibility, required context, expected output, exception path, human checkpoint, and suggested workflow piece, with a short reason for the mapping.
4. The author corrects the process and accepts or changes the proposed mapping. No backend generation occurs before the author can review the blueprint.
5. awd-builder generates or updates the relevant backend components and links each component to the SOP step(s) it implements.
6. The author can continue in advanced mode to manually add or customize components. Later regeneration must show changes and must not silently overwrite user-authored customization.
7. The author selects or changes one or more supported harnesses. awd-builder produces the target-specific artifacts from the same canonical source and reports unsupported or prompt-only capabilities.
8. The team evaluates representative successful, edge, and negative cases, records appropriate run outcomes, and revises the version-controlled source as the SOP changes.

## Functional requirements

- **FR-001:** The product MUST provide an SOP-first authoring path that accepts process descriptions in domain language without requiring the author to design backend components first.
- **FR-002:** The authoring path MUST capture triggers, actors, process steps, inputs, decisions, outputs, exact rules, exceptions, approval points, and examples when relevant.
- **FR-003:** The tool MUST ask for clarification when the SOP is ambiguous, conflicting, incomplete, or missing a policy detail needed to define behavior. It MUST NOT invent policy, thresholds, approval authority, or evidence requirements.
- **FR-004:** Before generating backend pieces, the tool MUST present an editable, domain-readable blueprint and explain the proposed mapping from SOP needs to workflow pieces.
- **FR-005:** The mapping MUST support multiple pieces for one step, reused pieces across steps, and steps that do not require an AI agent. The author MUST be able to accept, reject, or change a proposed mapping.
- **FR-006:** The human author MUST remain the source of truth for the SOP, rules, roles, and approval policy. AI-generated content MUST be reviewable and MUST NOT imply that a required human decision or approval has occurred.
- **FR-007:** The guided path MUST generate or update the canonical workflow source and backend pieces supported by awd-builder, including agents, skills, commands, deterministic scripts/checks, gates, and evaluations where appropriate.
- **FR-008:** Existing manual authoring and customization of backend workflow pieces MUST remain available as an advanced path and MUST interoperate with workflows created through the SOP-first path.
- **FR-009:** The canonical workflow source MUST be suitable for version control and MUST preserve domain knowledge and workflow intent independently of any single harness.
- **FR-010:** Changing the selected harness MUST allow target artifacts to be regenerated from the canonical source without requiring the author to re-enter the SOP or recreate its knowledge and evaluations.
- **FR-011:** Harness-specific adapters MUST communicate material capability differences, including where approval or deterministic enforcement is native, instruction-based, unsupported, or otherwise weaker. The tool MUST NOT imply equivalent execution guarantees where they do not exist.
- **FR-012:** Generated components MUST be traceable to their source SOP steps. Regeneration MUST identify changes and MUST NOT silently discard manual customizations or user-authored knowledge.
- **FR-013:** The workflow MUST support evaluation against domain-provided examples, including successful, edge, and negative cases, and retain evaluation definitions with the version-controlled workflow source.
- **FR-014:** The feature MUST remain domain-agnostic: examples and required structure MUST not assume software engineering, application development, or a specific business function.

## Acceptance scenarios

1. **Create from a non-software SOP:** Given an operations or research SOP written in domain language, when an author uses the guided path, then awd-builder proposes a readable step map and relevant workflow pieces without requiring the author to name agents, skills, or commands.
2. **Clarify policy gaps:** Given an SOP with an ambiguous eligibility rule or missing approval authority, when awd-builder reaches that point, then it asks the author and does not invent a threshold or proceed as if the policy were known.
3. **Review before generation:** Given a proposed workflow blueprint, when the author rejects or edits a step or mapping, then the accepted version is what drives backend generation.
4. **Preserve advanced authoring:** Given an existing manually built workflow, when its maintainer uses the advanced path, then the maintainer can continue to create and customize backend pieces without first converting the workflow into a new separate system.
5. **Switch harnesses:** Given a reviewed, version-controlled workflow targeting one supported harness, when the author selects another deliberately supported harness and regenerates outputs, then the SOP and canonical workflow knowledge remain intact and target limitations are reported.
6. **Protect customizations:** Given a generated backend component that a maintainer has manually customized, when the SOP changes and generation is repeated, then awd-builder shows the proposed change and does not silently overwrite the customization.
7. **Expose weak enforcement:** Given an approval gate mapped to a harness that can only represent it through instructions, when the workflow is published, then awd-builder clearly identifies that limitation so the operator can apply appropriate oversight.
8. **Evaluate workflow quality:** Given domain examples for normal and exceptional cases, when an author evaluates the workflow, then results can identify whether it followed the SOP, respected gates, surfaced missing information, and produced the expected outcomes—not only whether a backend component was selected.

## Success criteria

- **SC-001:** In usability evaluation with five domain experts, at least four can create and review a first blueprint for a non-software SOP without writing YAML or manually choosing backend pieces.
- **SC-002:** 100% of generated backend pieces in evaluated workflows identify the reviewed SOP step or steps they implement.
- **SC-003:** Switching between two deliberately supported harnesses preserves the canonical SOP, domain knowledge, approval policy, examples, and evaluation definitions without reauthoring them.
- **SC-004:** Every unsupported or weaker target capability identified by the adapter is reported before publication; the tool does not label prompt-only approval as enforced approval.
- **SC-005:** An existing manually authored workflow can continue through the advanced path and publish from the canonical source without requiring conversion to a separate authoring model.
- **SC-006:** Outcome evaluation can report results for normal, edge, and negative cases against domain-provided expectations, including gate behavior and escalation quality.

## Scope boundaries

- This feature designs and assembles workflows for execution by AI provider harnesses; it does not build a new AI runtime or replace those harnesses.
- It does not promise byte-for-byte parity or identical enforcement across harnesses.
- It does not autonomously approve domain policy or take consequential actions during workflow design.
- A new graphical application is not a prerequisite for this feature; the authoring experience may use the existing product interface unless the specification finds that insufficient.

## Guidance for `/speckit.specify`

Turn this input into a user-centered feature specification. Resolve implementation details during planning rather than assuming a particular new YAML schema or UI. Preserve backward compatibility for current manual plans where practical, and identify migration behavior if the canonical source model needs to evolve. Keep domain concepts in the authoring experience and treat harness-specific backend formats as projections of the reviewed canonical workflow.
