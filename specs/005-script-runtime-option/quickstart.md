# Quickstart Validation Guide: Script Runtime Option

**Feature**: `005-script-runtime-option`

## Prerequisites
- Virtual environment activated (`.venv`) with `awd-builder` installed in editable mode.

## 1. Run Existing & New Unit Tests
```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py"
```
Expected: All tests pass, including new tests for:
- Default `shell` runtime when neither `script_runtime` nor `scripts[].runtime` is provided.
- Plan-level `script_runtime` (`python`, `node`, `shell`) inheritance.
- Per-script `runtime` overriding plan-level `script_runtime`.
- Validation errors for unsupported `script_runtime` or `scripts[].runtime` values.
- `sync` generating `sh` command when `spec.yaml` omits `runtime`.

## 2. End-to-End CLI Smoke Check (Temporary Directory)
1. Create a temporary directory with a `workflow-plan.yaml` containing a script with no `runtime` and no `script_runtime`.
2. Run `awd-builder scaffold run <tmp>` and `awd-builder sync <tmp>`.
3. Verify `.awd-builder/canonical/scripts/<name>/spec.yaml` has `runtime: shell` and `entrypoint: run.sh`, `run.sh` exists, and synced gate instructions reference `sh .awd-builder/canonical/scripts/<name>/run.sh`.
4. Repeat with `script_runtime: node` at the top level and a per-script `runtime: python` override to verify precedence.
