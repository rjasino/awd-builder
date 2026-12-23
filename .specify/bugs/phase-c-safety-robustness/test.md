# Bug Verification: Phase C — Safety and Robustness (`scaffold` & `app`)

- **Slug**: phase-c-safety-robustness
- **Tested**: 2026-12-20T03:02:00+08:00
- **Assessment**: ./assessment.md
- **Fix**: ./fix.md
- **Result**: verified

## Summary

All Phase C fixes (C1–C3) are verified: `scaffold()` rejects unexpected file creations, modifications, and deletions outside the expected component/script path; `ensure_tools()` gates `uv` installation behind `--install-uv` while preserving `--dry-run`; and `supported_integrations()` parses live `specify integration list` output (42 keys) and raises `WorkflowError` on zero parsed rows.

## Checks Performed

| Check | Command / Action | Result | Notes |
|-------|------------------|--------|-------|
| Reproduction (C3 live CLI) | `$env:PYTHONPATH = "src"; python -c "from awd_builder.scaffold.app import supported_integrations; print(supported_integrations())"` | pass | Returned 42 integration keys from installed `specify integration list` |
| New / updated tests & regression suite | `$env:PYTHONPATH = "src"; python -m unittest tests.scaffold.test_app tests.scaffold.test_workflow_safety tests.cli.test_cli tests.scaffold.test_scaffold_memory tests.scaffold.test_scripts_gates tests.scaffold.test_sop_generation` | pass | `Ran 56 tests in 46.083s — OK` |
| Lint / type-check | `ruff check` | not-run | `ruff` is not installed on PATH in this environment |

## Output Excerpts

Live `supported_integrations()` check:
```text
['agy', 'alquimia', 'amp', 'auggie', 'bob', 'claude', 'cline', 'codebuddy', 'codex', 'command-code', 'copilot', 'cursor-agent', 'devin', 'docker-agent', 'droid', 'dsh', 'firebender', 'forge', 'gemini', 'generic', 'goose', 'grok', 'hermes', 'junie', 'kilocode', 'kimi', 'kiro-cli', 'lingma', 'mcode', 'muse', 'omp', 'opencode', 'pi', 'qodercli', 'qwen', 'rovodev', 'shai', 'tabnine', 'trae', 'vibe', 'zcode', 'zed']
```

Targeted unit & regression suite:
```text
Ran 56 tests in 46.083s

OK
```

## Residual Risks

- `ruff check` was not run because `ruff` is not available in the active shell environment.
- Full-repo `unittest discover` was not re-run in this step because Windows lacks symlink privileges (`WinError 1314`) for `tests/scaffold/test_script_runtime.py` and `tests/test_structure.py` has pre-existing baseline failures unrelated to Phase C (`plan/loader.py`, `scaffold/enhance.py`, `scaffold/interview.py`).
- C4 (concurrent component generation) was deferred as agreed in `assessment.md`.

## Recommendation

Close the bug — verified end-to-end for C1–C3. You can now mark C1–C3 as done in `docs/improvement-opportunities.md`.
