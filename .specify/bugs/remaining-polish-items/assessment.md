# Bug Assessment: Remaining Improvement Backlog Items (C4, D7, E1, E2)

- **Slug**: remaining-polish-items
- **Created**: 2026-12-20
- **Source**: `docs/improvement-opportunities.md` (unchecked items C4, D7, E1, E2)
- **Verdict**: valid
- **Severity**: low

## Report (verbatim or summarized)

Unchecked items from [docs/improvement-opportunities.md](file:///D:/Document/Projects/awd-builder/docs/improvement-opportunities.md):

- **C4.** (Optional) Generate independent components concurrently in `scaffold/workflow.py` with a worker limit and ordered output.
- **D7.** *(Deferred — out of scope for Phase D)* Break up the largest scaffold modules (`interview.py`, `scripts.py`, `enhance.py`) only if they keep growing.
- **E1.** Add missing tests: `validate_plan` folders (absolute, `..`) and duplicate names across kinds; `ensure_gitignore_rules` CRLF/no-slash variants; integration-table parser; `scripts/install.py`.
- **E2.** Add pytest/mypy (or pyright) settings to `pyproject.toml`; extend ruff `select` (e.g. `E,F,I,B,UP`).

## Symptom

Four checklist items remain unchecked in `docs/improvement-opportunities.md`: two concrete quality/test gaps (**E1** missing unit tests for `validate_plan`, `ensure_gitignore_rules`, and `scripts/install.py`; **E2** minimal ruff/tooling configuration in `pyproject.toml`), one optional performance enhancement (**C4** sequential component generation in `scaffold/workflow.py`), and one explicitly deferred refactor (**D7** splitting `interview.py`, `scripts.py`, and `enhance.py`, which are currently 391–407 lines — smaller than originally noted).

## Reproduction

1. Search `tests/` for `ensure_gitignore_rules` — returns zero matches.
2. Search `tests/` for `scripts/install.py` or `source_version` — no test file exists for `scripts/install.py`.
3. Search `tests/plan/` for `folders` / duplicate cross-kind component names — no dedicated negative tests exist for `validate_plan` folder validation or cross-kind duplicate names.
4. Inspect `pyproject.toml` lines 42–44 — `[tool.ruff]` only specifies `target-version = "py39"` and `line-length = 120`, with no `lint.select`, pytest, or type-checker configuration.
5. Inspect `src/awd_builder/scaffold/workflow.py` lines 194–281 — component and script generation loops execute sequentially, wrapping each call in `_run_guarded_agent` which snapshots the entire `target` tree.

## Suspected Code Paths

- `src/awd_builder/plan/validation.py:85-105` — `validate_plan` calls `check_folders()` and tracks `seen` across `ITEM_KINDS` to reject duplicate names across kinds.
- `src/awd_builder/core/fs.py:32-53` — `ensure_gitignore_rules` handles CRLF/LF splitting, leading/trailing slash deduplication variants, and missing trailing newline; currently untested.
- `src/awd_builder/scaffold/app.py` & `tests/scaffold/test_app.py:98-114` — `supported_integrations` already has two tests covering unicode/ASCII tables, filtering `none`, and zero-row error raising (only minor edge cases remain unexercised).
- `scripts/install.py:1-52` — `source_version()`, `installed_version()`, and `main()` have no automated tests.
- `pyproject.toml:20-21,42-44` — `[project.optional-dependencies].dev` and `[tool.ruff]` lack expanded lint rules and type-checker/pytest configuration.
- `src/awd_builder/scaffold/workflow.py:88-100,194-281` — `_run_guarded_agent` diffs the full `target` directory before and after each agent invocation, making naive multi-threading unsafe without per-worker isolation.
- `src/awd_builder/scaffold/interview.py` (403 lines), `src/awd_builder/scaffold/scripts.py` (391 lines), `src/awd_builder/scaffold/enhance.py` (407 lines) — below the 443–447 lines reported in `docs/improvement-opportunities.md`; D7 remains deferred.

## Root Cause Hypothesis

These items are expected backlog debt left over after Phases A–D and E3 were completed rather than a single functional regression. Confidence: high.

## Proposed Remediation

**Preferred**: Address **E1** and **E2** directly, and keep **C4** and **D7** clearly documented/deferred (or implement **C4** only with proper snapshot isolation):

1. **E1 (Tests)**:
   - Add `validate_plan` negative tests (absolute paths, `..` traversal in `folders`, duplicate component name across `agents`/`skills`/`commands`) in `tests/plan/`.
   - Add `ensure_gitignore_rules` tests in `tests/core/test_lib.py` (CRLF input, no-leading-slash / trailing-slash deduplication, missing trailing newline, creating a new `.gitignore`, idempotent re-run).
   - Add minor edge-case tests for `supported_integrations` in `tests/scaffold/test_app.py` (e.g., blank/header/separator-only table rows) if not already covered.
   - Add unit tests for `scripts/install.py` (`source_version`, `installed_version`, `main` already-current / fresh install / upgrade paths with mocked `subprocess.run`).
2. **E2 (Tooling in `pyproject.toml`)**:
   - Extend `[tool.ruff.lint]` with `select = ["E", "F", "I", "B", "UP"]` (and fix any resulting lint warnings cleanly, or document scoped ignores if needed for `py39` compatibility).
   - Add minimal `[tool.mypy]` or `[tool.pyright]` settings (and note whether to leave optional dev deps unchanged or add them) plus `[tool.pytest.ini_options]` if pytest is used, keeping `python -m unittest discover -s tests` as the primary zero-extra-dep test runner.
3. **C4 (Optional concurrency)**:
   - Do **not** blindly wrap `_run_guarded_agent` in `ThreadPoolExecutor` against the shared `target` directory, because concurrent writes will trigger false-positive `unexpected file(s)` errors in `_snapshot_tree`.
   - Either keep C4 explicitly deferred/won't-do for now, or isolate each worker in a temporary copy / validate changes against the combined expected set after batch completion while printing results in deterministic order.
4. **D7 (Deferred module split)**:
   - Leave unchecked/deferred with updated line counts (`interview.py`: 403, `scripts.py`: 391, `enhance.py`: 407) since the doc states "only if they keep growing."
5. Update `docs/improvement-opportunities.md` checkboxes to match the completed work once `/speckit-bug-fix` lands.

**Alternatives**:
- Also implement **C4** in the same fix pass using `ThreadPoolExecutor` with batch snapshot verification — higher complexity and risk for an optional feature compared to landing E1+E2 first.

**Files likely to change**:
- `tests/plan/test_harness_plans.py` (or a new `tests/plan/test_validation_edges.py`)
- `tests/core/test_lib.py`
- `tests/scaffold/test_app.py`
- `tests/test_install_script.py` (new)
- `pyproject.toml`
- `docs/improvement-opportunities.md` (checkboxes & line-count notes)
- *(Only if C4 is chosen)* `src/awd_builder/scaffold/workflow.py` and `tests/scaffold/test_workflow_safety.py`

**Tests to add or update**:
- `validate_plan` rejects absolute folder paths, `..` folder segments, and duplicate names across kinds.
- `ensure_gitignore_rules` handles CRLF, leading/trailing slash variants, missing trailing newline, and idempotency.
- `supported_integrations` edge cases (whitespace/separator lines, empty stdout).
- `scripts/install.py` mocked tests for `source_version`, `installed_version`, no-op upgrade, fresh install, and version upgrade.

## Risks & Considerations

- **Ruff rule expansion (`E,F,I,B,UP`)**: Enabling `I` (isort), `B` (bugbear), and `UP` (pyupgrade) across the repo may trigger widespread import-sorting or style diffs. Scope carefully so `/speckit-bug-fix` doesn't churn unrelated files unnecessarily.
- **Python 3.9 compatibility**: `pyproject.toml` declares `requires-python = ">=3.9"` and `target-version = "py39"`; any `UP` fixes or type annotations must remain valid on Python 3.9.
- **C4 snapshot safety**: Concurrent execution in `scaffold/workflow.py` without isolating snapshots would break the C1 unexpected-change safety check.
- **Over-scoping D7**: Splitting 391–407 line cohesive modules without growth pressure adds churn without fixing a bug.

## Open Questions

- [NEEDS CLARIFICATION: Should `/speckit-bug-fix` execute **E1 + E2 only** (keeping C4 optional and D7 deferred), or also implement **C4** concurrent scaffolding?]
- [NEEDS CLARIFICATION: For **E2**, should `mypy`/`pyright`/`pytest` be added to `[project.optional-dependencies].dev`, or only configured in `pyproject.toml` while keeping `unittest` as the primary runner?]
