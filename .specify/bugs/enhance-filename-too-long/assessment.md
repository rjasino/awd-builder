# Bug Assessment: `enhance` fails with `[WinError 206] The filename or extension is too long` on Windows

- **Slug**: enhance-filename-too-long
- **Created**: 2026-12-19
- **Source**: pasted text + screenshot
- **Verdict**: valid
- **Severity**: high

## Report (verbatim or summarized)

> when I try to execute enhance command it show this error, can you check the cause of this error

Screenshot terminal output (in `PS D:\Document\Projects\game-ako-content>`):

```text
Apply changes to blueprint.yaml? [y/N]: y
error: [WinError 206] The filename or extension is too long
```

## Symptom

When running `awd-builder enhance` on Windows with the `antigravity` generator, confirming `Apply changes to blueprint.yaml? [y/N]: y` fails immediately with `error: [WinError 206] The filename or extension is too long` instead of updating `workflow-plan.yaml` and syncing harness outputs.

## Reproduction

1. On Windows, open a project using `generator: antigravity` (e.g., `D:\Document\Projects\game-ako-content`) that has a non-trivial `blueprint.yaml` and `workflow-plan.yaml`.
2. Run `awd-builder enhance` with a process-level enhancement request.
3. At the prompt `Apply changes to blueprint.yaml? [y/N]:`, enter `y`.
4. Observe `error: [WinError 206] The filename or extension is too long` (and `blueprint.yaml` is rolled back by `_restore_text_file`).

## Suspected Code Paths

- `src/awd_builder/core/process.py:83-94` (`run_agent`, `tool_name == "antigravity"`) — passes the entire `prompt` string as a command-line argument (`"-p", prompt`) to `exe` (`agy`) instead of via `stdin` or a temporary file.
- `src/awd_builder/core/process.py:140-155` (`run`) — invokes `subprocess.run(args, ...)`, which on Windows hits `CreateProcess`'s 32,767-character command-line limit (or 8,191 characters for `.cmd` shims) and raises `OSError: [WinError 206] The filename or extension is too long`.
- `src/awd_builder/scaffold/enhance.py:330-348` (`enhance_workflow`) — after `y` is confirmed for `blueprint.yaml`, builds `inc_prompt` via `build_workflow_plan_incremental_prompt(original_plan_yaml, bp_diff or "(updated)", updated_bp)` and passes it to `_run_yaml_generator` -> `run_agent`.
- `src/awd_builder/scaffold/enhance_prompts.py:65-84` (`build_workflow_plan_incremental_prompt`) — embeds the blueprint diff, the full updated `blueprint.yaml`, and the full `workflow-plan.yaml` into a single prompt string, making it much larger than the earlier classification and blueprint-enhancement prompts.
- `src/awd_builder/cli/commands/enhance.py:29-31` (`run`) — catches `(WorkflowError, OSError)` and prints `f"error: {error}"`, surfacing the raw `WinError 206` message.

## Root Cause Hypothesis

In `src/awd_builder/core/process.py:83-94`, the `antigravity` branch of `run_agent` is the only generator backend that passes `prompt` inline on the command line (`[exe, "-p", prompt, ...]`), whereas `claude-code` and `codex` pass `prompt` via `stdin` (`{"input": prompt}`) and `opencode` writes `prompt` to a temporary `prompt.md` file (`--file`). During `enhance_workflow` (`src/awd_builder/scaffold/enhance.py:338-343`), the incremental workflow-plan update prompt concatenates the blueprint diff, the entire updated `blueprint.yaml`, and the entire `workflow-plan.yaml`. On Windows, passing this combined prompt as a CLI argument exceeds the OS command-line length limit, causing `subprocess.run` to raise `[WinError 206] The filename or extension is too long`. Confidence: **high**.

## Proposed Remediation

**Preferred**: Update the `antigravity` branch in `run_agent` (`src/awd_builder/core/process.py:83-94`) so large prompts are not passed on the command line. Verify how `agy` accepts stdin or file input (per `agy --help`, `--input-format stream-json` reads NDJSON messages from stdin when paired with `--output-format stream-json`, or check whether `agy -p` / `agy -p -` reads text from stdin) and pass the prompt via `stdin` (or a temporary prompt file if supported) instead of inline `-p <prompt>`.

**Alternatives**:
- Pass `prompt` inline only when `len(prompt)` is below a safe Windows threshold and fall back to stdin/file above it — simpler diff, but still leaves two code paths to test and maintain; uniform stdin/file delivery is cleaner.
- Reduce `build_workflow_plan_incremental_prompt` size — insufficient on its own, because any large `blueprint.yaml`, `workflow-plan.yaml`, or canonical file enhancement with `antigravity` on Windows will still hit the same `WinError 206` limit.

**Files likely to change**:
- `src/awd_builder/core/process.py`
- `tests/core/test_lib.py`

**Tests to add or update**:
- Update existing `antigravity` unit tests in `tests/core/test_lib.py` (`test_antigravity_generator_uses_json_output_and_extracts_response`, `test_antigravity_read_only_run_uses_plan_mode_and_surfaces_json_errors`) to assert the updated `run()` invocation (stdin payload / flags).
- Add a regression test in `tests/core/test_lib.py` passing a very long prompt (> 32,768 characters) to `run_agent("antigravity", ...)` and verifying `prompt` is not placed in `args`.

## Risks & Considerations

- `agy` CLI flag compatibility: if using `--input-format stream-json`, `--output-format` must also be `stream-json` (per `agy --help`) and the JSON response parser in `run_agent` (`src/awd_builder/core/process.py:97-109`) must be updated to parse stream-json output rather than single-object `json`.
- Other commands using `run_agent("antigravity", ...)` (e.g., `blueprint`, `scaffold`, `enhance --scope plan`, canonical file enhance, `evals`) are also affected by this same bug on Windows and will all benefit from fixing `run_agent`.

## Open Questions

- Resolved (see `fix.md` and `test.md`): Confirmed against live `agy` that `-p -` treats `"-"` as a literal prompt, and `agy` requires `-p "" --input-format stream-json --output-format stream-json` with NDJSON `{"event": "user", "message": {"content": prompt}}` on `stdin`. Verified live with a 45,030-character prompt.
