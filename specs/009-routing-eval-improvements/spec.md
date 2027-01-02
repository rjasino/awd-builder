# Feature Specification: Routing Evaluation Process Improvements

**Feature Branch**: `009-routing-eval-improvements`

**Created**: 2027-01-02

**Status**: Draft

**Input**: User description: "Read docs/improvement-evals.md and implement improvement for evals process."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Preserve Per-Harness Results and Compare Across Harnesses (Priority: P1)

As a workflow author juggling three or more agent harnesses (e.g., running evaluations for one harness today and another tomorrow), I want each harness's evaluation results to be saved independently without overwriting previous harnesses' results, and I want to view a single comparison table across all evaluated harnesses and models.

**Why this priority**: Currently, running an evaluation for a second harness overwrites the results saved from the previous harness, preventing side-by-side comparison and forcing wasteful re-runs. Preserving per-harness results directly solves the user's core day-to-day workflow problem and forms the foundation for multi-harness quality gates.

**Independent Test**: Run routing evaluations for one harness, then run them for a second harness independently; verify both result sets remain intact and can be viewed together in a unified comparison matrix showing route × harness × model pass rates and run freshness.

**Acceptance Scenarios**:

1. **Given** a project with routing eval cases and previously saved results for harness A, **When** the user runs evaluations for harness B only, **Then** harness A's saved results remain untouched and harness B's results are saved separately.
2. **Given** saved results for multiple harnesses (whether run individually or in a single multi-harness run), **When** the user views the comparison summary, **Then** they see a matrix displaying pass rates by route, harness, and model along with timestamps and staleness indicators if workflow files or eval cases changed since a harness was last evaluated.
3. **Given** a user wants to run evaluations across several harnesses in one command, **When** they specify multiple harnesses, **Then** each harness is evaluated independently, its results are stored separately, and one combined comparison summary is produced.
4. **Given** a user wants to diagnose failures for a specific harness, **When** they invoke failure diagnosis targeting that harness, **Then** diagnosis reads that harness's saved results without affecting other harnesses' results.

---

### User Story 2 - Run Multiple Trials with Risk-Based Pass-Rate Gates (Priority: P1)

As a workflow author, I want to run each routing case multiple times (e.g., 3–5 trials) in clean environments and evaluate results as pass rates against risk-based thresholds (stricter for critical routes, configurable for standard routes), so that flaky routing is surfaced rather than masked by a single lucky or unlucky run.

**Why this priority**: Agent routing is non-deterministic. Judging routing on a single pass/fail run creates false confidence and noisy regressions. Trial-based pass rates with risk-based gates are essential to treat evals as a reliable release check.

**Independent Test**: Execute a routing suite with a configured trial count (e.g., 3 trials) against a fixture where one standard route passes 2/3 times and one critical route fails 1/3 times; verify pass rates are computed accurately, the critical route fails its 100% gate, and the summary reports trial counts and sample-size confidence context.

**Acceptance Scenarios**:

1. **Given** a routing eval suite containing both standard and critical cases, **When** the user runs the suite with multiple trials (e.g., 3 or 5), **Then** every case is executed the requested number of times in an isolated clean state and each case records per-trial outcomes and an overall pass rate.
2. **Given** a critical case fails even one trial out of N, **When** the evaluation finishes, **Then** the gate fails and reports a non-zero outcome regardless of the overall pass rate.
3. **Given** standard (non-critical) cases meet or exceed the configured standard threshold (default 90%), **When** all critical cases pass 100% of trials, **Then** the evaluation passes.
4. **Given** a completed multi-trial evaluation, **When** the user reads the report, **Then** it includes pass counts, pass rates per case and per route, threshold outcomes, and a clear caveat when sample size is small so zero failures are not mistaken for absolute certainty.

---

### User Story 3 - Treat Approved Cases as Frozen Assets with Safe Case Generation (Priority: P2)

As a workflow author, I want routing eval cases to support structured contract metadata (route under test, case type, criticality, expected route, and forbidden "must not" routes), and I want case generation to propose or append new cases without overwriting my approved frozen cases.

**Why this priority**: Regenerating the entire eval file destroys reviewed test cases and breaks trend comparability over time. Treating approved cases as a stable, version-controlled asset ensures routing quality is measured against a consistent contract.

**Independent Test**: Start with an approved frozen routing eval file containing existing cases; invoke case generation and verify existing approved cases are preserved intact while new proposed cases are appended or placed in a reviewable location without silently altering approved cases.

**Acceptance Scenarios**:

1. **Given** an existing routing eval file with approved cases, **When** the user runs case generation without forcing an overwrite, **Then** existing approved cases remain unchanged and newly proposed cases are added as distinct unapproved/proposed entries or written to a separate proposal area.
2. **Given** a routing case specifying `type` (`positive`, `paraphrase`, `near-miss`, or `none`), `critical`, `expect`, and `must_not`, **When** the suite is validated and executed, **Then** the system checks both that the expected route is chosen and that no `must_not` route is chosen.
3. **Given** an existing legacy routing eval file that omits the new optional fields, **When** the user runs evaluations, **Then** it continues to work without requiring manual migration.
4. **Given** a project with overlapping or ambiguous routes, **When** a user defines a routing contract (when to trigger, when not to trigger, and nearest neighbor), **Then** generated proposals cover positive, paraphrase, near-miss, and none-of-the-above case types.

---

### User Story 4 - Separate Frozen, Holdout, and Fresh Eval Sets (Priority: P2)

As a workflow author, I want to maintain three distinct routing eval sets — a frozen regression set, a holdout set to detect overfitting, and a fresh exploratory set — with different gating behaviors so exploratory failures inform improvements without breaking builds.

**Why this priority**: Tuning route descriptions against the only test set leads to overfitting. Separating frozen, holdout, and fresh sets keeps regression checks reliable while still encouraging periodic exploration for new edge cases.

**Independent Test**: Create a workflow with frozen, holdout, and fresh case sets; run each set independently and confirm frozen/holdout enforce gating rules while fresh reports findings without failing the gate, and confirm a valid fresh case can be promoted into the frozen set.

**Acceptance Scenarios**:

1. **Given** a user selects the fresh (exploratory) set, **When** one or more exploratory cases fail, **Then** failures are clearly reported as findings to review, while the run exits without treating exploratory failures as a broken build gate.
2. **Given** a user selects the holdout set, **When** they run evaluations, **Then** holdout cases are never modified by case generation and are excluded from failure-analysis prompts used for tuning descriptions.
3. **Given** a user reviews a failing fresh case and confirms it represents a valid contract requirement, **When** they promote that case into the frozen set, **Then** the frozen set preserves all prior approved cases and includes the newly promoted case without duplicates.

---

### User Story 5 - Verify Routes from Observed Execution Traces (Priority: P3)

As a workflow author, I want route detection to prefer actual tool, skill, or command calls recorded in each harness's execution trace rather than trusting the model's self-reported text, so evaluation results reflect what the harness actually invoked.

**Why this priority**: A model can claim in prose that it used one skill while actually invoking another or none at all. Trace-based verification eliminates false positives caused by misleading self-reports.

**Independent Test**: Feed simulated harness traces where the prose claims route A while the trace records a tool/skill call for route B; verify the evaluator records route B as the actual route, and when a trace contains no observable route call, records that fallback/unverified state explicitly.

**Acceptance Scenarios**:

1. **Given** a harness emits a trace containing a tool, skill, or command call, **When** the evaluator scores the trial, **Then** the detected route comes from the observed trace call rather than the model's free-text claim.
2. **Given** a harness trace shows a conflicting self-report versus actual invocation, **When** results are recorded, **Then** the trial reflects the observed invocation and flags the mismatch for diagnosis.
3. **Given** a harness does not expose a structured tool/skill call for a trial, **When** the evaluator scores that trial, **Then** it records the detection source explicitly (e.g., trace-verified vs. self-reported fallback) so reviewers can distinguish high-confidence results from fallback detections.

---

### Edge Cases

- What happens when a user runs `evals run` for a harness that has never been evaluated before while two other harnesses already have saved results? The new harness's results are added alongside existing ones without modifying prior files, and the comparison matrix includes all three.
- What happens when a comparison summary is requested and one harness's results were generated against an older version of the canonical workflow or eval file? That harness's column is marked as stale with the timestamp difference rather than silently mixed as equivalent.
- What happens when a single trial times out or the harness process crashes? That trial is recorded as a failed/errored trial with diagnostic output, and remaining trials and harnesses continue executing.
- What happens when a `must_not` route is invoked even though the expected route was also referenced? The trial fails and records the forbidden route violation.
- What happens when a case has `type: none` and the harness invokes any workflow route instead of declining? The trial fails.
- What happens when `--trials` is set to an invalid value (e.g., `0` or negative)? The command fails immediately with a clear, actionable error message.
- What happens when a user runs case generation while a holdout set exists? Holdout cases are never read into generation prompts or overwritten.
- What happens when promoting a fresh case whose ID already exists in the frozen set? The system refuses to overwrite the existing frozen case and instructs the user to rename or resolve the conflict.
- What happens when a project has legacy single-file results (saved before per-harness storage existed)? Existing files remain readable by diagnosis and comparison views without breaking backward compatibility.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST store routing evaluation results separately per evaluated harness by default so running one harness never overwrites saved results from another harness.
- **FR-002**: System MUST allow users to run routing evaluations for a single harness OR multiple harnesses in one command, while preserving the existing single-harness invocation workflow.
- **FR-003**: System MUST provide a cross-harness comparison view (matrix of route × harness × model) that aggregates saved per-harness results, displays pass rates and run timestamps, and flags stale results whose canonical workflow or eval case snapshot differs from the current workspace.
- **FR-004**: System MUST allow failure diagnosis to target a specific harness's saved results directly (and continue supporting explicit custom result paths).
- **FR-005**: System MUST support running each routing case for a configurable number of independent trials (default 1 for fast backward-compatible checks, supporting 3–5 or more trials per run) in isolated clean environments per trial.
- **FR-006**: System MUST calculate and report pass counts and pass rates per case, per route, and overall, rather than only a binary single-run pass/fail.
- **FR-007**: System MUST enforce configurable risk-based pass-rate gates: critical cases MUST meet a 100% pass rate (every trial passes) by default, and standard cases MUST meet a configurable threshold (default 90%).
- **FR-008**: System MUST include a statistical sample-size note in evaluation summaries clarifying the confidence limits of small trial counts.
- **FR-009**: System MUST support routing case contract fields — `route`, `type` (`positive`, `paraphrase`, `near-miss`, `none`), `critical`, `expect` (compatible with existing `expected`), and `must_not` — while maintaining full backward compatibility with existing eval files that omit optional fields.
- **FR-010**: System MUST validate that `must_not` routes are not invoked and that `type: none` cases do not trigger a workflow route.
- **FR-011**: System MUST preserve approved frozen routing cases during case generation by default, appending proposed cases (or writing them to a separate reviewable set) without overwriting existing approved cases unless the user explicitly forces replacement.
- **FR-012**: System MUST support three distinct routing eval sets: `frozen` (default, gates builds), `holdout` (protected from generation and tuning prompts to prevent overfitting), and `fresh` (exploratory; failures are reported as findings without failing the gate).
- **FR-013**: System MUST allow promoting selected approved cases from the `fresh` set into the `frozen` set without overwriting or duplicating existing frozen cases.
- **FR-014**: System MUST prefer observed tool, skill, or command calls from harness execution traces over model self-reported prose when determining which route was invoked, using a data-driven per-harness trace extraction adapter.
- **FR-015**: System MUST record the detection source (`trace` vs. `self-report` fallback) for each trial and flag mismatches when a model's prose conflicts with its observed trace call.
- **FR-016**: System MUST support optional custom output/summary overrides while keeping per-harness default paths predictable, human-readable, and safe from overwriting plan or eval case files.
- **FR-017**: System MUST validate all new configuration values, flags, and case fields (trial count >= 1, threshold between 0 and 100, valid case types, valid route IDs) and fail with clear, actionable messages on invalid input.

### Key Entities

- **Routing Case**: A single reviewed test case representing a user prompt and its expected routing contract (`id`, `route`, `type`, `critical`, `prompt`, `expect`, `must_not`, optional approval/set status).
- **Eval Set**: A named collection of routing cases serving a distinct purpose: `frozen` (regression gate), `holdout` (unseen overfitting check), or `fresh` (periodic exploratory discovery).
- **Trial Outcome**: The result of executing one routing case once against one harness and model in a clean environment (`trial_index`, `passed`, `detected_route`, `detection_source`, `violated_must_not`, `mismatch_flagged`, error/timeout details, duration).
- **Harness Eval Run**: The persisted evaluation record for a single harness, model, and eval set, containing workflow/eval snapshots, run timestamp, pinned harness/model metadata, per-case aggregated pass rates, gate status, and individual trial outcomes.
- **Comparison Matrix**: A derived summary combining saved Harness Eval Runs across multiple harnesses and models by route, highlighting pass rates, gate status, and stale snapshots.
- **Routing Contract**: Optional metadata per route describing trigger conditions, non-trigger exclusions, and most easily confused neighboring routes, used to guide case generation and review.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Running evaluations sequentially for 3 different harnesses (one command per harness) preserves 100% of each harness's individual results with zero overwrites.
- **SC-002**: Users can view a single side-by-side comparison matrix across all evaluated harnesses and models in under 5 seconds without re-running any agent calls.
- **SC-003**: Running a 5-case suite with `--trials 3` executes 15 isolated trials, accurately reports per-case pass rates, and blocks the gate on 100% of critical-route single-trial failures.
- **SC-004**: Running case generation on a repository with existing approved frozen cases preserves 100% of approved cases untouched while surfacing new proposed cases for review.
- **SC-005**: Exploratory failures in the `fresh` set exit cleanly as informational findings (100% non-blocking), while equivalent failures in `frozen` enforce configured risk-based gates.
- **SC-006**: When simulated harness traces contain a real tool/skill invocation that contradicts prose output, 100% of trials are scored against the observed trace call and flagged for the mismatch.
- **SC-007**: 100% of existing legacy routing eval files continue to validate and run without requiring edits.

## Assumptions

- Users evaluate workflows across multiple agent harnesses iteratively (one harness at a time) as well as occasionally in batches across several harnesses.
- Default pass-rate thresholds follow the guidance in `docs/improvement-evals.md`: 100% for `critical: true` routes and 90% for standard routes, both user-overridable.
- Default trial count remains `1` to keep quick local checks fast and backward-compatible; users opt into multi-trial runs (recommended 3–5) when gating or comparing harnesses.
- Single-harness execution (`--harness <name>`) remains supported alongside multi-harness invocation and a standalone comparison view.
- Existing legacy single-file results (`evals/results.json`) remain readable for backward compatibility with existing workflows and CI scripts.
- Per-harness trace extraction uses each harness's existing CLI output format where available; when a harness does not emit structured invocation data in its output, the evaluator explicitly falls back to response parsing and labels the detection source accordingly.
- Routing contract descriptions are optional and authored alongside workflow components or eval metadata so existing plans remain valid without modification.
- No new third-party runtime dependencies are required; all reporting, aggregation, and statistical notes use built-in capabilities.
