# Execution Report: User-Facing `README.md`

## Summary

Updated `README.md` to serve as a user-facing usage guide for `awd-builder`, leaving contributor and architecture documentation in `docs/architecture.md`.

## Changes Made

- **`README.md`**:
  - Reorganized into a user-focused flow: Overview, Prerequisites, Installation, Quick Start, User Guide (plan configuration, canonical editing/enhancing/syncing, per-harness overrides, project memory, routing evals, Spec Kit app projects), Command Reference, Output Locations, and Contributing link.
  - Fixed stale references to canonical paths (`.awd-builder/canonical/` instead of `.agents/`) and added Antigravity to the overview, prerequisites, and output-locations table.
  - Removed developer-focused sections (`## Development`, checkout testing, release tagging, compatibility notes, and source layout) in favor of linking to `docs/architecture.md`.
- **`src/awd_builder/__init__.py`**:
  - Bumped `__version__` from `0.3.0` to `0.3.1`.

## Verification

- Ran `.venv\Scripts\python.exe -m unittest discover -s tests`: **107 tests passed** in 3.233s.
- No new unit tests were added because only documentation and `__version__` were modified.
