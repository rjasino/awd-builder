# Quickstart: Validate the Restructure

## Prerequisites

- Python >=3.9, a virtual environment (`python -m venv .venv`).

## Setup

```powershell
.venv\Scripts\activate
pip install -e .
```

## Validation scenarios

1. **Baseline (run before any move)** — capture reference behavior:
   ```powershell
   python -m unittest discover -s tests
   awd-builder --help > baseline-help.txt
   ```
   Golden-output fixtures for `sync` across all harnesses are committed at this step.

2. **After each refactor step** — suite stays green:
   ```powershell
   python -m unittest discover -s tests
   ```
   Expected: all tests pass; only patch targets/imports differ from baseline.

3. **CLI unchanged**:
   ```powershell
   awd-builder --help | Compare-Object (Get-Content baseline-help.txt)
   python -m awd_builder --help
   ```
   Expected: no diff; both entry points work. See [contracts/public-interface.md](contracts/public-interface.md).

4. **Structure rules** (automated test): no module >~400 lines, `core` imports no sibling package, no cross-module private imports. Rules defined in [data-model.md](data-model.md).

5. **Packaging**:
   ```powershell
   pip install build; python -m build
   ```
   Expected: wheel contains `awd_builder/resources/{templates,skills,commands}`; `tests/test_package_data.py` passes from an installed copy.

6. **Contributor onboarding**: follow only `README.md`/`docs/architecture.md` to install, test, and run the CLI in <10 minutes.
