# Research: Routing Evaluation Process Improvements

**Feature**: `009-routing-eval-improvements` | **Date**: 2027-01-02

## R1: Per-Harness Result Storage Layout

- **Decision**: Default routing eval results to `evals/results/<harness>.json` and `evals/results/<harness>.md` (and outcome results to `evals/results/<harness>.outcomes.json`), while keeping `--output` and `--summary` as explicit overrides and keeping legacy `evals/results.json` readable by `diagnose` and `compare`.
- **Rationale**: Each run has its own `eval_harness`, `eval_model`, `run_at`, `component_snapshot`, and `evals_sha256`. Storing one file per harness guarantees zero overwrites when users run harnesses iteratively (`evals run . --harness opencode` today, `--harness claude-code` tomorrow), preserves clean git diffs, and avoids breaking the `awd-builder-routing-eval-results` schema.
- **Alternatives considered**:
  - *Single merged `evals/results.json` keyed by harness*: rejected because partial failures or concurrent runs risk clobbering sibling harness entries, and `evals diagnose` expects one run payload.
  - *Flat `evals/results-<harness>.json`*: workable, but grouping under `evals/results/` keeps `evals/` tidy as more harnesses, sets, and comparison reports (`evals/results/comparison.md`) are added.

## R2: Multi-Harness Execution & Comparison Matrix

- **Decision**: Keep `--harness <name>` working as before, allow it to be repeated (e.g., `--harness opencode --harness claude-code`) or passed as `--all-harnesses` (evaluating all configured eval-capable harnesses in `workflow-plan.yaml`), and add `awd-builder evals compare` to aggregate saved `evals/results/<harness>.json` (plus optional legacy `evals/results.json`) into a route × harness × model Markdown/JSON comparison matrix with staleness flags.
- **Rationale**: Satisfies both workflows without forcing users to re-run slow agent CLIs: iterative single-harness testing updates that harness's file and can refresh the comparison view instantly, while CI or release checks can run several harnesses in one invocation.
- **Alternatives considered**:
  - *Comma-separated `--harness opencode,codex`*: rejected as the primary syntax because `argparse` `choices=` and `action="append"` are cleaner, scriptable, and match existing `--only` repeatable flag convention in `cli/commands/evals.py`.

## R3: Multi-Trial Execution & Risk-Based Pass-Rate Gates

- **Decision**: Add `--trials N` (default `1`, validated `>= 1`), `--threshold PCT` (default `90.0` for standard routes, `0.0 <= PCT <= 100.0`), and `--critical-threshold PCT` (default `100.0` for `critical: true` routes). Record both per-case aggregated metrics (`trials`, `passed_count`, `failed_count`, `pass_rate`, `gate_passed`) and individual `trial_results` inside the saved JSON payload. Include a rule-of-three 95% confidence upper bound note (`3 / N` when `k = 0`) whenever sample sizes are small.
- **Rationale**: Directly implements `docs/improvement-evals.md` ("3–5 trials is a common starting point", "every trial must pass for critical routes, and 90% for the rest", "with 20 independent trials and zero failures, the true failure rate could still be about 15% (95% confidence). With 60, it's about 5%."). Using the rule-of-three requires zero third-party dependencies.
- **Alternatives considered**:
  - *Defaulting `--trials` to 3*: rejected because it triples runtime and cost for existing users running quick checks; users opt in with `--trials 3` or `--trials 5`.
  - *Global pass rate gate only*: rejected because a single critical-route failure could be hidden behind a 95% overall score.

## R4: Frozen Case Schema, Eval Sets, and Non-Destructive `evals init`

- **Decision**: Extend the YAML case schema with optional backward-compatible fields (`route`, `type` in `positive|paraphrase|near-miss|none`, `critical`, `expect` as alias for `expected`, `must_not` string or list, `status` in `approved|proposed`). Organize sets under:
  - `frozen` (default): `evals/routing.yaml` (existing default `EVAL_FILE`)
  - `holdout`: `evals/holdout.yaml` (never read by `evals init` or tuning prompts)
  - `fresh`: `evals/fresh.yaml` (exploratory; non-blocking exit code `0` even on failures)
  Make `evals init` preserve existing approved cases by default: when `evals/routing.yaml` already exists without `--force`, generate proposals into `evals/fresh.yaml` (or append `status: proposed` entries when `--set frozen --append` is chosen). Add `awd-builder evals promote <id...>` to move selected cases from `fresh` into `frozen` without overwriting or duplicating existing IDs.
- **Rationale**: Preserves 100% backward compatibility with existing `evals/routing.yaml` files and tests while treating approved frozen cases as version-controlled source assets. Separating `holdout` and `fresh` prevents overfitting and keeps exploratory runs informative rather than noisy.
- **Alternatives considered**:
  - *Requiring `status: approved` on existing cases*: rejected because it would break legacy `evals/routing.yaml` files; omitting `status` defaults to `approved`.
  - *Using a single YAML file with a `set:` tag per case*: rejected because a single file makes it too easy for LLM generation or failure-analysis prompts to accidentally see holdout cases.

## R5: Trace-Based Route Detection Adapters

- **Decision**: Add a data-driven trace extraction layer in `src/awd_builder/evals/traces.py` mapping each supported eval harness (`opencode`, `claude-code`, `codex`, `antigravity`) to a pure extraction function returning `(detected_route, detection_source, observed_calls)`. When `run_agent` output contains structured JSON/stream-json tool or skill calls (such as Antigravity `stream-json` events or tool-call records), extract the invoked skill/agent/command route from the trace. When a harness emits plain text only or no route tool call appears, fall back to `parse_route(stdout)` and record `detection_source = "self-report"`. When both exist and disagree, record the trace route as `actual` and set `mismatch_flagged = True`.
- **Rationale**: Matches Constitution Principle IV (data-driven harness dispatch rather than scattered `if harness == ...` chains) and Principle II (pure functions that are hermetically unit-testable with fixture traces).
- **Alternatives considered**:
  - *Requiring every harness CLI to emit JSON before scoring*: rejected because some harness CLIs in non-interactive read-only mode emit plain text depending on version; explicit `detection_source` labeling keeps scoring accurate and transparent.

## R6: Backward Compatibility & Zero New Dependencies

- **Decision**: Keep all changes strictly within Python standard library + existing `PyYAML` dependency. Keep `awd-builder-routing-eval-results` format name with additive optional fields and bump `version` to `2` when multi-trial fields are emitted while continuing to load `version: 1` payloads in `diagnose` and `compare`.
- **Rationale**: Aligns with Constitution Principle III (Predictable CLI Contract) and Principle V (Minimal Dependencies & Portability).
