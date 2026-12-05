# Quickstart Validation Guide

## Prerequisites

- Python `>=3.9` in `.venv/` with `awd-builder` installed in editable mode (`pip install -e .[dev]`)

## End-to-End Validation Scenarios

### 1. Run Full Hermetic Test Suite

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -t .
```

Expected: All unit, CLI, validation, and help-snapshot tests pass with exit code `0`.

### 2. Verify 3-Layer Pipeline (`interview` → `init` → `run`)

In a temporary workspace containing a sample SOP file `docs/sop.md`:

1. **Extract SOP Blueprint**:
   ```powershell
   awd-builder scaffold interview . --sop-file docs/sop.md --approve
   ```
   - Verify `blueprint.yaml` is created with `sop:` and **without** `agents`, `skills`, `commands`, `scripts`, `gates`, or `sop.steps[].mapping`.
   - Verify `docs/sop.md` is byte-for-byte unchanged.

2. **Synthesize Workflow Plan**:
   ```powershell
   awd-builder scaffold init . --dry-run
   awd-builder scaffold init .
   ```
   - Verify `workflow-plan.yaml` is created with `agents`, `skills`, `commands`, `blueprint: blueprint.yaml`, `sop_steps` provenance, and **without** a top-level `sop:` block.

3. **Generate Canonical & Harness Files**:
   ```powershell
   awd-builder scaffold run .
   ```
   - Verify `scaffold run` reads `workflow-plan.yaml` (even though `blueprint.yaml` is present) and writes `.awd-builder/canonical/` and harness outputs.

### 3. Verify `blueprint sync` Drift Detection

1. Append a rule to `docs/sop.md`.
2. Run:
   ```powershell
   awd-builder blueprint sync .
   ```
   - Verify `blueprint.yaml`'s `sop:` section and `sop.sources` hashes update, while `docs/sop.md` and `workflow-plan.yaml` remain unmodified.

### 4. Verify Backwards-Compatible Template Fallback

In an empty temporary directory without `blueprint.yaml`:
```powershell
awd-builder scaffold init . --template general
```
- Verify starter `workflow-plan.yaml` is written from the `general` preset.
