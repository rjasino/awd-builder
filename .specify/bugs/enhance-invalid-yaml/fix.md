# Bug Fix: Extract YAML from prose-wrapped enhancement output and suppress plan-confirmation prompts

- **Slug**: enhance-invalid-yaml
- **Fixed**: 2026-12-18T13:16:00+08:00
- **Assessment**: ./assessment.md
- **Status**: applied

## Summary

Updated `extract_yaml_text` in `src/awd_builder/scaffold/interview.py` to extract fenced YAML blocks even when the agent wraps them in conversational prose (such as `Please review the plan and confirm:`), and updated the YAML-returning enhancement prompts in `src/awd_builder/scaffold/enhance_prompts.py` to explicitly instruct the agent not to ask for confirmation or emit surrounding prose.

## Changes

| File | Change | Notes |
|------|--------|-------|
| `src/awd_builder/scaffold/interview.py` | modified | Updated `extract_yaml_text` to search for fenced `yaml`/`yml` or generic code blocks inside prose when the full output is not a single fence |
| `src/awd_builder/scaffold/enhance_prompts.py` | modified | Added anti-confirmation / no-prose instruction to `build_blueprint_enhance_prompt`, `build_workflow_plan_incremental_prompt`, and `build_plan_enhance_prompt` |
| `tests/scaffold/test_interview.py` | added test | Added `test_extract_yaml_text_strips_surrounding_prose` |
| `tests/scaffold/test_enhance_unified.py` | added test | Added `test_process_enhance_extracts_yaml_wrapped_in_plan_prose` |

## Diff Highlights (optional)

```python
def extract_yaml_text(raw_text: str) -> str:
    """Extract YAML text from model output, stripping optional code fences and prose."""
    text = raw_text.strip()
    for pattern in (
        r"^```(?:ya?ml)?\s*\n(.*?)\n```\s*$",
        r"```ya?ml\s*\n(.*?)\n```",
        r"```\s*\n(.*?)\n```",
    ):
        match = re.search(pattern, text, re.DOTALL | re.IGNORECASE)
        if match:
            return match.group(1).strip()
    return text
```

## Tests Added or Updated

- `tests/scaffold/test_interview.py::InterviewScaffoldTests.test_extract_yaml_text_strips_surrounding_prose` — verifies `extract_yaml_text` extracts the YAML body when preceded by `Please review the plan and confirm:` and followed by trailing text.
- `tests/scaffold/test_enhance_unified.py::UnifiedEnhanceTests.test_process_enhance_extracts_yaml_wrapped_in_plan_prose` — verifies `enhance_workflow(..., scope_arg="process")` succeeds when `run_agent` returns `Please review the plan and confirm:\n```yaml\n...\n````.

## Local Verification

- Commands run: `$env:PYTHONPATH="src"; python -m unittest tests/scaffold/test_interview.py tests/scaffold/test_enhance_unified.py tests/core/test_lib.py -q` → `Ran 36 tests in 0.347s`, `OK`.

## Deviations from Assessment

- Left `src/awd_builder/core/process.py` (`run_agent`) unchanged: `agy -p --help` shows `--mode` only accepts `accept-edits`, `auto`, and `plan`, and `tests/core/test_lib.py` explicitly tests `write=False` using `plan` mode for read-only safety. Suppressing confirmation prose in `enhance_prompts.py` and extracting fenced YAML from prose in `interview.py` addresses the issue without weakening `write=False` read-only guarantees.
- Left `src/awd_builder/scaffold/enhance.py` unchanged because `tests/test_structure.py` already flags it at 406 code lines, and PyYAML's `YAMLError` already surfaces the offending line when no valid YAML block is present.

## Follow-ups

- Re-run `awd-builder enhance --instructions docs/enhancement.md --scope auto` in `D:\Document\Projects\second-seat-real` (or run `/speckit-bug-test slug=enhance-invalid-yaml`).
