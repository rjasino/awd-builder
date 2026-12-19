# Bug Fix: Pass Antigravity prompts via `stream-json` stdin instead of CLI arguments

- **Slug**: enhance-filename-too-long
- **Fixed**: 2026-12-19
- **Assessment**: ./assessment.md
- **Status**: applied

## Summary

Updated the `antigravity` branch of `run_agent` in `src/awd_builder/core/process.py` to send prompts over `stdin` using `--input-format stream-json --output-format stream-json` rather than passing the entire prompt inline via `-p <prompt>`. This prevents `subprocess.run` from hitting Windows's 32,767-character command-line length limit (`[WinError 206] The filename or extension is too long`) when `enhance` (or any other command) sends large prompts to `agy`.

## Changes

| File | Change | Notes |
|------|--------|-------|
| `src/awd_builder/core/process.py` | modified | Switched `antigravity` in `run_agent` to `-p "" --input-format stream-json --output-format stream-json` with NDJSON `stdin` payload and added `_extract_antigravity_result` helper |
| `tests/core/test_lib.py` | modified | Updated the two existing `antigravity` `run_agent` tests for `stream-json` and added `test_antigravity_long_prompt_is_sent_via_stdin_not_cli_args` |

## Diff Highlights

```python
    if tool_name == "antigravity":
        args = [
            exe,
            "-p",
            "",
            "--input-format",
            "stream-json",
            "--output-format",
            "stream-json",
            "--mode",
            "accept-edits" if write else "plan",
            *model_args,
        ]
        stream_input = json.dumps({"event": "user", "message": {"content": prompt}}) + "\n"
        code, stdout, stderr = run(args, cwd, {"input": stream_input}, timeout)
```

## Tests Added or Updated

- `tests/core/test_lib.py::RunAgentTests.test_antigravity_generator_uses_json_output_and_extracts_response` — verifies `stream-json` flags, NDJSON `stdin` payload, and `result` event extraction.
- `tests/core/test_lib.py::RunAgentTests.test_antigravity_read_only_run_uses_plan_mode_and_surfaces_json_errors` — verifies `plan` mode and error extraction from `stream-json` `result` events.
- `tests/core/test_lib.py::RunAgentTests.test_antigravity_long_prompt_is_sent_via_stdin_not_cli_args` — verifies a 40,000-character prompt is sent via `stdin` and omitted from CLI `args`.

## Local Verification

- Commands run:
  - `$env:PYTHONPATH="src"; python -m unittest tests/core/test_lib.py` → `Ran 9 tests in 0.009s — OK`
  - `$env:PYTHONPATH="src"; python -m unittest discover -s tests` → `Ran 235 tests in 26.150s` (`failures=2, skipped=3`); the only 2 failures are pre-existing `tests/test_structure.py` checks (`test_no_cross_module_private_imports` on `plan/loader.py` and `test_no_module_exceeds_max_code_lines` on `scaffold/enhance.py` and `scaffold/interview.py`), unrelated to this fix.
- Manual checks:
  - Verified live `agy -p "" --input-format stream-json --output-format stream-json --mode plan` accepts `{"event":"user","message":{"content":"..."}}` on `stdin` and emits a terminal `{"event":"result","result":{"status":"SUCCESS",...}}` NDJSON line on `stdout`.

## Deviations from Assessment

None. Resolved the open question from `assessment.md` by confirming that `agy` requires `--input-format stream-json --output-format stream-json` with `{"event": "user", "message": {"content": prompt}}` on `stdin` (because `-p -` treats `"-"` as a literal prompt).

## Follow-ups

- Re-test `awd-builder enhance` in `D:\Document\Projects\game-ako-content` with `/speckit-bug-test slug=enhance-filename-too-long`.
