The fix is to **stop treating generated test cases as the test**. Cases should be a fixed, reviewed asset, and results should be judged as pass rates rather than a single pass or fail.

**1. Write a routing contract first**

For each route, state what should trigger it, what shouldn't, and which neighbor it's most easily confused with. Test cases come from this contract, so it stays stable even when the wording changes.

**2. Freeze the cases**

Let an LLM draft them once, review them, commit them to git, and only add or change them deliberately. If you use `awd-builder`, treat the `evals/routing.yaml` from `evals init` as source code, not build output.

```yaml
- id: refund-003
  route: skill/refunds
  type: near-miss # positive | paraphrase | near-miss | none
  critical: true
  prompt: "Can you check if this order was already paid?"
  expect: skill/order-status
  must_not: skill/refunds
```

**3. Keep two more sets beside it**

- A **holdout set** that you never look at while tuning descriptions, so you know you didn't overfit.
- A **fresh set**, regenerated periodically to explore. A failure here is a finding, not a broken build. Decide whether the case is wrong, the route description is ambiguous, or one harness behaves differently. Then add valid cases to the frozen set.

**4. Expect harnesses to differ**

The same skill can behave differently across agent frameworks, so don't require identical outputs. Require each one to meet the same bar:

- Run each case several times in a clean environment. 3–5 trials is a common starting point.
- Report a matrix of route × harness × model, with versions pinned.
- Set gates by risk, for example every trial must pass for critical routes, and 90% for the rest.
- Detect the route from the tool or skill call in the trace, not from the model saying what it used. Each harness needs a small adapter for this.

**5. Fix the route, not the test**

When cases fail, sharpen the descriptions ("use when… do not use when…") or merge overlapping skills. Avoid pasting the failing prompt into the description.

For routes that must never go wrong, such as payments or deletes, don't rely on model routing alone. Use an explicit slash command, a script or a hook that enforces the condition.

**What you can actually guarantee**

You can't prove routing will always be right. You can show it meets a threshold on a known set. Small samples prove less than they seem: with 20 independent trials and zero failures, the true failure rate could still be about 15% (95% confidence). With 60, it's about 5%.

For `awd-builder`, I'd consider these next steps: make `evals init` append proposed cases without overwriting approved ones, add `--trials`, and have `evals run` accept several harnesses and output one comparison table.
