**Your thesis**

- Software automated manual SOPs. With AI, the interface to work shifts from apps to orchestration and workflow, with agents, skills, and slash commands as the layer people use. This can be reached through apps, CLIs, or IDEs.
- Building apps has become so fast that software increasingly becomes something built for its creator rather than something paid for.

**Where we ended up agreeing**

- Software doesn't disappear but moves down a layer to become the backbone: records, deterministic logic, and APIs the workflow calls.
- Deterministic parts belong in small scripts inside the workflow, so the harness orchestrates and scripts handle what must never vary.
- Security and accountability are old problems that persist, and they become the main human responsibility. The human role shifts from operator to governor: setting policies, thresholds, and escalation, and owning outcomes.
- Designing for where models are heading is legitimate, so build guardrails you can thin out as models improve.

**My remaining caveats**

- The seam between probabilistic and deterministic steps is where failures happen. The fix is enforcement in the harness: agent proposes, script or human commits for anything irreversible or high-stakes.
- Security risks like prompt injection grow with adoption.
- Improvement requires capturing run data and having quality evals, not just routing checks.
- "Build your own" is cheap to start, but maintenance and accountability remain.

**Jev (TypeSafe AI)**
It returns typed, calibrated probabilistic decisions instead of text, which deterministic code can then act on. It improves the seam by making decisions thresholdable, though they remain probabilistic. It suits routing, classification, and validation, not open-ended tasks.

**Daedalus**
It follows the philosophy well ("prompts are the program, scripts are the guardrails") and has a strong deterministic runtime with gates, a hash-chained journal, and clear artifacts. But enforcement is still prompt-followed until a later phase, and its benchmark results aren't published. You pointed out that it only serves software development, so it's a source of patterns, not a template.

**awd-builder**
Its strengths are one canonical workflow synced across many harnesses, domain-agnostic structure, consent-based memory, and routing evals. Gaps:

- No first-class scripts or gates (your "only paid orders proceed" rule would stay a prompt sentence).
- Evals test routing only.
- No run trace.
- No front door for the domain expert.
- A software-flavored default template.
- Weaker enforcement on harnesses with fallbacks.

**Suggested next steps**

1. Add gates and approvals to the plan, compiled to script checks plus per-harness permissions.
2. Add scripts with schema-validated outputs.
3. Add an interview step that turns a domain expert's description into the plan.
4. Add outcome evals using the expert's examples and negative gate tests.
5. Add a simple run log.

The open question I raised was where you draw the line between what stays deterministic software and what becomes agentic workflow. A clear rule for that would make AWD easier to teach.
