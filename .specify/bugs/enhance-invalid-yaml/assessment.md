# Bug Assessment: `awd-builder enhance` fails with invalid YAML from blueprint enhancement agent

- **Slug**: enhance-invalid-yaml
- **Created**: 2026-12-18T12:59:53+08:00
- **Source**: pasted text (screenshot of terminal output)
- **Verdict**: valid
- **Severity**: high

## Report (verbatim or summarized)

User ran `awd-builder enhance --instructions docs/enhancement.md --scope auto` in `D:\Document\Projects\second-seat-real`:

```text
PS D:\Document\Projects\second-seat-real> awd-builder enhance --instructions docs/enhancement.md --scope auto
Classified enhancement scope: process (The request adds a new process layer and updates the underlying SOP to support mechanics-focused multiplayer, gacha, and survival games.)
error: blueprint enhancement returned invalid YAML: mapping values are not allowed here
  in "<unicode string>", line 3, column 35:
    Please review the plan and confirm:
                                      ^
```

## Symptom

`awd-builder enhance --scope auto` successfully classifies the enhancement as `process`, then fails during the blueprint enhancement step with `error: blueprint enhancement returned invalid YAML: mapping values are not allowed here` pointing to `Please review the plan and confirm:` on line 3. The expected behavior is for `enhance` to receive valid `blueprint.yaml` YAML from the generator, validate it, display a diff, and prompt the user to confirm applying the changes.

## Reproduction

1. In a project with an existing `blueprint.yaml` (using a generator CLI such as `claude-code` or `antigravity`), run `awd-builder enhance --instructions <file.md> --scope auto` with a process-level enhancement request.
2. Scope classification succeeds (`Classified enhancement scope: process ...`).
3. `enhance_workflow` invokes `_run_yaml_generator(..., label="blueprint enhancement")` (`src/awd_builder/scaffold/enhance.py:322-324`), which calls `run_agent(..., write=False)`.
4. The generator returns text containing `Please review the plan and confirm:` (either as prose before a YAML fence or as a plan-mode confirmation message without raw YAML), causing `yaml.safe_load(extract_yaml_text(stdout))` to raise `yaml.YAMLError`.

   (Note: The specific `generator` in `D:\Document\Projects\second-seat-real\blueprint.yaml` and its raw `stdout` were not inspected directly; see `fix.md` and `test.md` for how both prose-wrapped YAML fences and plan-mode confirmation prompts were addressed.)

## Suspected Code Paths

- `src/awd_builder/scaffold/enhance.py:166-191` (`_run_yaml_generator`) & `src/awd_builder/scaffold/enhance.py:322-324` (`enhance_workflow`) — runs the generator with `write=False` and passes `stdout` through `extract_yaml_text(stdout)` directly to `yaml.safe_load(...)`.
- `src/awd_builder/core/process.py:55-94` (`run_agent`) — maps `write=False` to `--permission-mode plan` for `claude-code` (line 67) and `--mode plan` for `antigravity` (line 91). Running in `plan` mode primes the agent CLI to behave as an interactive planner asking the user to review/confirm a plan (e.g. `"Please review the plan and confirm:"`) rather than outputting raw YAML.
- `src/awd_builder/scaffold/interview.py:280-288` (`extract_yaml_text`) — uses `re.match(r"^```(?:ya?ml)?\s*\n(.*?)\n```\s*$", text, re.DOTALL | re.IGNORECASE)`. Because it is anchored at both `^` and `$`, any leading or trailing prose around a fenced YAML block causes `extract_yaml_text` to return the entire unstripped output, which fails `yaml.safe_load` when prose lines contain `:`.
- `src/awd_builder/scaffold/enhance_prompts.py:39-61` (`build_blueprint_enhance_prompt`) — asks for valid YAML only, which conflicts with the CLI's `plan` mode behavior when `write=False` is used.

## Root Cause Hypothesis

There are two compounding causes (confidence: **high**):

1. **Generator invoked in `plan` mode for YAML synthesis (`src/awd_builder/core/process.py:67,91`)**: `_run_yaml_generator` passes `write=False` to `run_agent` to keep the call read-only. For `claude-code` and `antigravity`, `run_agent` translates `write=False` into `--permission-mode plan` / `--mode plan`. In `plan` mode, the agent's system instructions tell it to formulate a plan and ask for user confirmation (`Please review the plan and confirm:`), which directly conflicts with returning pure YAML.
2. **Brittle YAML extraction (`src/awd_builder/scaffold/interview.py:280-288`)**: Even when the model includes a valid ```` ```yaml ... ``` ```` block after conversational prose, `extract_yaml_text` fails to extract it because its regex requires the entire response to start and end with the code fence. As a result, the prose line `Please review the plan and confirm:` is passed to `yaml.safe_load`, triggering `mapping values are not allowed here` at the trailing colon.

## Proposed Remediation

**Preferred**:
1. Decouple "read-only data/YAML generation" from interactive `plan` mode in `src/awd_builder/core/process.py` (`run_agent`): avoid passing `--permission-mode plan` / `--mode plan` for non-interactive structured-output calls (or use CLI flags that disable file-editing tools without entering plan-approval mode), so the agent does not emit plan-confirmation prompts instead of YAML.
2. Harden `extract_yaml_text` in `src/awd_builder/scaffold/interview.py` to search for a fenced ```` ```yaml ```` / ```` ```yml ```` / ```` ``` ```` block anywhere in `raw_text` when the full-string match fails, stripping surrounding prose before calling `yaml.safe_load`.
3. Include a short excerpt of `stdout` (or extracted text) in the `WorkflowError` raised by `_run_yaml_generator` (`src/awd_builder/scaffold/enhance.py:188`) so future YAML parse failures show what the agent actually returned.

**Alternatives**:
- Update `extract_yaml_text` only to strip leading/trailing prose around a YAML fence. Trade-off: low risk, but if `plan` mode causes the agent to ask for confirmation *without* emitting a YAML block, `enhance` will still fail.

**Files likely to change**:
- `src/awd_builder/core/process.py`
- `src/awd_builder/scaffold/interview.py`
- `src/awd_builder/scaffold/enhance.py`
- `tests/scaffold/test_interview.py`
- `tests/scaffold/test_enhance_unified.py`

**Tests to add or update**:
- `extract_yaml_text` handles responses with leading/trailing prose around a ```` ```yaml ... ``` ```` block (e.g. `"Please review the plan and confirm:\n```yaml\n...\n```"`).
- `run_agent` command construction tests verifying read-only YAML generation does not trigger interactive plan-confirmation mode.
- `enhance_workflow` unit test verifying `process`-scope blueprint enhancement succeeds when generator output wraps YAML in prose.

## Risks & Considerations

- Changing `write=False` behavior in `run_agent` affects all read-only callers (`blueprint_init.py`, `blueprint_sync.py`, `interview.py`, `evals/`). Any replacement for `plan` mode must still guarantee the agent cannot modify workspace files when `write=False`.
- Extracting the first/last fenced block in `extract_yaml_text` must be careful if a YAML string value itself contains nested code fences; matching the outermost ```` ```yaml ```` block or preferring `yaml`-tagged fences mitigates this.

## Open Questions

- Resolved/superseded (see `fix.md` and `test.md`): `fix.md` updated `extract_yaml_text` to strip surrounding prose around fenced YAML blocks and updated `enhance_prompts.py` to suppress confirmation prompts without weakening `write=False` `plan` mode; live inspection of `D:\Document\Projects\second-seat-real` remained unexecuted (`test.md` result: `partial`).
