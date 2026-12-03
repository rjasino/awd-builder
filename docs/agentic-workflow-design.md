# Agentic Workflow Design: Teaching Outline

**Purpose:** A guide for teaching the idea of Agentic Workflow Design (AWD), its practical boundary with conventional software, and the design principles that make agentic systems governable.
**Prepared:** 2026-12-02
**Audience assumption:** Technically curious builders and practitioners who understand ordinary software workflows but may be new to agent harnesses.
**Basis:** Arohbi's thesis, caveats, and notes on Jev (TypeSafe AI), Daedalus, and awd-builder, supplied in the brief. Those project descriptions are treated here as the brief's assessment, not independently verified claims.

## Core teaching thesis

Software automated manual standard operating procedures (SOPs). AI changes the interface to work: people increasingly describe an outcome and govern an orchestration of agents, skills, and commands, reached through apps, command-line interfaces, or IDEs. Meanwhile, because building software is becoming faster, more software can be made for its creator's own needs instead of being purchased as a general product.

Software does not disappear. It moves beneath the workflow and remains the backbone: records, APIs, and deterministic logic. The workflow decides what to do next; conventional code should enforce the parts that must happen consistently.

> **Working definition:** Agentic Workflow Design is the practice of designing human-governed workflows in which AI agents handle context-dependent work, while deterministic software enforces rules, validates outputs, and commits consequential actions.

## Learning outcomes

By the end, learners should be able to:

1. Explain how AI shifts the work interface from operating individual apps toward orchestrating workflows.
2. Distinguish probabilistic decisions from deterministic operations, and identify where each belongs.
3. Apply a practical rule for deciding what stays conventional software and what becomes agentic workflow.
4. Design an enforcement seam that prevents an agent's unvalidated proposal from directly causing an irreversible or high-stakes action.
5. Explain why governance, security, run data, evaluation, maintenance, and accountability remain human responsibilities.

## Suggested teaching sequence

### 1. Start with the interface shift

- **Opening question:** What if the work interface were not a collection of apps, but a workflow you could describe and supervise?
- Start with SOPs: people follow steps across forms, messages, databases, and tools.
- Software automated many of those steps; AI makes it practical to delegate variable interpretation and coordination as well.
- Agents, skills, and slash commands become a layer for invoking and composing work. Apps, CLIs, and IDEs are different access points to that layer.
- Connect this to custom software: when building becomes cheap, more tools are tailored to the builder's own process.

**Teaching point:** The interface changes; software remains underneath.

### 2. Show the layers of an AWD system

Present the system as four cooperating layers:

1. **Human governance:** goals, policies, thresholds, approvals, escalation, and ownership of outcomes.
2. **Workflow harness:** context, routing, agent and skill selection, tool access, state transitions, and enforcement.
3. **Agentic work:** interpretation, synthesis, drafting, classification, and other tasks where context or language makes a fixed rule brittle.
4. **Software backbone:** records, APIs, small scripts, schemas, and deterministic business rules.

Emphasize that an agent is one component. The designed workflow includes the rules around it, the tools it can reach, and the people who remain accountable.

### 3. Teach the boundary rule

Use this as the memorable decision rule:

> **Use an agent to interpret; use deterministic code to enforce; require a human when the consequence or uncertainty warrants it.**

Ask three questions about each step:

1. **Is the input meaning context-dependent or ambiguous?** If yes, an agent may interpret, classify, or propose.
2. **Must the result obey an exact invariant every time?** If yes, encode that invariant in a script, schema, database constraint, or other deterministic control.
3. **Could a wrong action cause material, irreversible, or high-stakes harm?** If yes, require a human approval or a tightly bounded commit rule.

Examples:

| Work | Good default | Why |
| --- | --- | --- |
| Summarize a request and identify its likely intent | Agent | The input is variable and meaning-based. |
| Decide whether a payment is eligible under an exact policy | Agent proposes structured fields; deterministic check applies the policy | Interpretation may help, but the invariant must be enforced. |
| Send a refund or delete a record | Scripted commit behind authorization or human approval | The action has a consequential side effect. |
| Calculate a fixed fee or reconcile exact totals | Deterministic code | The answer should not vary with phrasing or model behavior. |
| Draft a response for a person to review | Agent | A human can judge tone, completeness, and context before use. |

The line is not “AI versus software.” It is whether a step needs judgment, whether it has an invariant, and what happens if it is wrong.

### 4. Make the seam visible

Draw the critical handoff:

```text
Request and context
       ↓
Agent interprets and proposes typed data
       ↓
Schema validation + deterministic policy checks
       ↓
Human approval when required
       ↓
Script commits the side effect and records the outcome
```

- The seam between probabilistic interpretation and deterministic action is a primary failure point.
- A prompt that says “only paid orders proceed” is guidance, not enforcement.
- Validate structure and meaning-relevant fields; check the actual business invariant in executable logic.
- The agent proposes. A script or authorized human commits irreversible or high-stakes actions.
- Structured, typed, calibrated decisions can make outputs thresholdable and easier to validate. They remain probabilistic; downstream checks still matter.

### 5. Explain governance, security, and responsibility

- The human role shifts from operating every step to governing the system: setting policies, thresholds, access, escalation, and acceptable error rates.
- Accountability does not transfer to the model. A person or organization still owns the outcome.
- Prompt injection and untrusted content become more consequential as agents gain access to tools and data.
- Constrain permissions, isolate untrusted input where possible, validate tool arguments, and require approvals for sensitive actions.
- Build guardrails for current model limits, while designing them so they can be thinned as measured capability improves. Do not assume improvement; demonstrate it with evaluations.
- “Build your own” may be cheap to start. Maintenance, security updates, operational ownership, and accountability continue afterward.

### 6. Show how AWD improves over time

Teach a feedback loop, not just a routing diagram:

1. Record a run trace: inputs, relevant context, model and tool choices, proposals, checks, approvals, actions, and outcomes, with sensitive data handled appropriately.
2. Gather representative successful, failed, and edge-case examples from domain experts.
3. Evaluate outcome quality as well as routing: correctness, policy compliance, omissions, escalation quality, and user impact.
4. Add negative tests for gates, such as unpaid orders, malformed outputs, conflicting instructions, missing authorization, or ambiguous cases.
5. Update workflow, scripts, permissions, and evaluations based on observed failures.

**Teaching point:** Without run data and quality evaluations, a workflow may look organized while its real-world performance remains unknown.

## Case studies from the brief

Use these as examples of design patterns and trade-offs, not as endorsements or universal templates.

### Jev (TypeSafe AI): structured probabilistic decisions

- The brief describes Jev as returning typed, calibrated probabilistic decisions rather than free-form text.
- This can improve the seam: deterministic code can validate fields and apply thresholds to routing, classification, or validation decisions.
- The judgment remains probabilistic. This pattern is useful for bounded decisions, not a substitute for an agent in open-ended work or for downstream enforcement.

### Daedalus: deterministic runtime and explicit artifacts

- The brief values its philosophy of prompts as program and scripts as guardrails, along with a deterministic runtime, gates, a hash-chained journal, and clear artifacts.
- The stated caveat is that enforcement remains prompt-followed until a later phase, and benchmark results are not published.
- Its software-development focus makes it a source of patterns rather than a general-purpose AWD template.

### awd-builder: portable workflow configuration

- The brief highlights one canonical workflow synced across harnesses, domain-agnostic structure, consent-based memory, and routing evaluations.
- The noted gaps are no first-class scripts or gates, routing-only evaluations, no run trace, no domain-expert front door, a software-flavored default template, and weaker enforcement where a harness has fallbacks.
- This makes a useful teaching example of portability: syncing workflow definitions is valuable, but portability alone does not provide enforcement or prove outcome quality.

## Learner activity: design a paid-order workflow

Give learners this scenario: an assistant receives a request to fulfill an order. Some requests are ambiguous; only paid orders may proceed; fulfillment is a consequential side effect.

Ask learners to mark each step as agentic, deterministic, or human-approved:

1. Read the request and identify the order.
2. Look up the order record.
3. Interpret an ambiguous note and propose the intended action.
4. Validate the proposed order ID and action against a schema.
5. Check paid status against the system of record.
6. Ask for human review if identity, intent, or payment state is unclear.
7. Commit fulfillment only after enforced checks pass.
8. Record the decision, checks, approval, and outcome.

**Debrief prompts:**

- Where did you place the probabilistic/deterministic seam?
- Which rule would fail if it existed only in a prompt?
- What evidence would show the workflow is improving?
- Who owns a mistaken fulfillment, and what policy or control would reduce recurrence?

## Suggested board or slide outline

1. **The old interface:** people follow SOPs across apps.
2. **The new interface:** people describe outcomes and govern an orchestration.
3. **The software beneath it:** records, APIs, and deterministic logic remain essential.
4. **The boundary rule:** interpret with agents; enforce with code; approve consequential actions.
5. **The seam:** agent proposal → schema and policy checks → approval → commit.
6. **The governor role:** access, thresholds, escalation, accountability.
7. **The learning loop:** run trace → examples → outcome evaluations → revisions.
8. **The trade-offs:** Jev, Daedalus, and awd-builder as patterns with limits.
9. **The exercise:** design the paid-order workflow.
10. **Closing question:** which steps require judgment, which require invariants, and who is accountable?

## Closing synthesis

AWD is not simply adding an agent to an app. It is designing the workflow around probabilistic capabilities: deciding where they add judgment, where deterministic software must hold the line, when a human must approve, and how outcomes are observed and improved. The clearest boundary is set by variability, invariants, and consequence.

## Source note

This outline was developed from the ideas and project assessments in the user's supplied brief. No external project claims or benchmarks were independently checked.
