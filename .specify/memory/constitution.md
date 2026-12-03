<!--
Sync Impact Report (temporary; remove before committing)
- Version change: 1.0.0 -> 1.1.0
- Modified principles:
  - IV. Maintainable Module Design: updated from flat module names (`cli.py`, `lib.py`, etc.) to subpackages by responsibility (`cli/`, `core/`, `plan/`, `sync/`, `evals/`, `scaffold/`, `resources/`)
- Added sections: none
- Removed sections: none
- Deferred TODOs: none
- Templates reviewed: no template changes required by this amendment
-->
# awd-builder Constitution

## Core Principles

### I. Pythonic, Typed, Readable Code
All code under `src/awd_builder/` MUST target the minimum supported interpreter declared in
`pyproject.toml` (`requires-python`, currently >=3.9) and MUST follow PEP 8 and PEP 257.
- New and modified public functions, methods, and module-level constants MUST carry type hints;
  `from __future__ import annotations` MUST be used where 3.9 syntax would otherwise fail.
- Public modules, classes, and functions MUST have a docstring stating purpose and, when
  non-obvious, side effects (files written, subprocesses run).
- Filesystem paths MUST use `pathlib.Path`; string concatenation of paths is prohibited.
- Bare `except:` and silent `except Exception: pass` are prohibited; catch the narrowest
  exception and either handle it or re-raise as `WorkflowError`.
- Functions SHOULD stay small and single-purpose; a function that needs a long explanatory
  comment SHOULD be split instead.

Rationale: a CLI that rewrites users' agent configuration must be easy to read and review, and
type hints and docstrings catch misuse before it reaches a user's repository.

### II. Test-First Quality (NON-NEGOTIABLE)
Every behavior change MUST be covered by an automated test written before or together with the
implementation, and the test MUST fail without the change.
- Tests live in `tests/`, are named `test_<module>.py`, and use the standard `unittest` framework
  (runnable by both `python -m unittest` and `pytest`).
- Bug fixes MUST include a regression test that reproduces the bug first.
- Tests MUST be hermetic: use `tempfile` directories, never the real home directory or the
  working tree, and MUST NOT require network access, installed agent CLIs (`claude`, `opencode`,
  `codex`, `agy`), or `npx`. External processes MUST be isolated with `unittest.mock.patch`.
- Every CLI subcommand, sync output (per harness), and config/plan validation rule MUST have
  tests for the success path and at least one failure path.
- The full suite MUST pass before merge; skipping or deleting a test to make a change pass is
  prohibited without a documented reason in the pull request.

Rationale: output generation across many harnesses is regression-prone; fast hermetic tests are
the only safe way to change it.

### III. Predictable CLI Contract
The `awd-builder` command is the public interface, and its behavior MUST be stable and scriptable.
- Commands are defined with `argparse` in `cli.py` and MUST return an integer exit code from
  `main(argv=None)`: `0` on success, non-zero on any failure.
- Normal output MUST go to stdout; diagnostics and errors MUST go to stderr with an actionable
  message (what failed and how to fix it). Raw tracebacks MUST NOT reach users for expected
  failures; expected failures MUST be raised as `WorkflowError` and reported by `main`.
- Commands that write files MUST be idempotent: re-running with unchanged input MUST produce no
  diff, and MUST NOT overwrite user-owned content without an explicit flag or prior detection.
- Removing or renaming a subcommand, flag, plan field, or generated file layout is a breaking
  change and MUST follow the versioning rules in Governance and the Development Workflow.

Rationale: users and CI pipelines depend on exit codes and file output; surprises destroy trust.

### IV. Maintainable Module Design
The package MUST keep clear subpackage boundaries by responsibility: `cli/` parses arguments and
dispatches; domain logic lives in focused subpackages (`plan/`, `sync/`, `evals/`, `scaffold/`);
dependency-free shared helpers, constants, and errors live in `core/`; bundled non-Python assets
live in `resources/`.
- `cli/` MUST NOT contain business logic beyond argument handling and error reporting.
- Logic MUST be written as pure functions that take inputs and return results wherever possible;
  I/O and subprocess calls MUST be confined to thin, separately testable functions.
- Harness-specific behavior MUST be driven by data (tables/constants such as the harness name
  lists in `core/constants.py`) rather than duplicated `if harness == ...` chains.
- Duplication appearing a third time MUST be extracted into `core/` or a dedicated module.
- Dead code, commented-out code, and unused imports MUST be removed, not retained.
- Packaged non-Python assets (templates, skills, commands) MUST be listed in `pyproject.toml`
  `package-data` and covered by a test that confirms they load.

Rationale: seven-plus harness targets will keep growing; data-driven, well-bounded modules keep
the cost of adding one low.

### V. Minimal Dependencies & Portability
The tool MUST remain installable with `pipx`/`uv tool` on Windows, macOS, and Linux.
- Runtime dependencies MUST stay minimal (currently only `PyYAML`); adding a runtime dependency
  requires written justification in the pull request and a version bound in `pyproject.toml`.
- Code MUST NOT assume a path separator, shell, or line ending; use `pathlib`, `os.pathsep`,
  and explicit `encoding="utf-8"` and newline handling when reading or writing text files.
- Subprocess calls MUST pass argument lists (never `shell=True` with interpolated input),
  MUST validate or quote any user-supplied values, and MUST handle a missing executable with a
  clear error.
- YAML MUST be parsed with `yaml.safe_load` only.
- Development-only tools (linters, formatters, test runners) MUST NOT be runtime dependencies.

Rationale: a small, portable, safe footprint is what makes a scaffolding CLI easy to install and
trust.

## Python Technical Standards

- **Language/runtime**: Python, minimum version as declared in `pyproject.toml`; no syntax or
  standard-library features newer than that minimum.
- **Layout**: `src/` layout with the package at `src/awd_builder/`; version is single-sourced in
  `awd_builder.__version__`; entry point is `awd_builder.cli:main`.
- **Packaging**: `pyproject.toml` with setuptools; generated artifacts (`build/`, `dist/`,
  `*.egg-info/`, `__pycache__/`) MUST NOT be committed.
- **Environment**: development MUST occur in a virtual environment (`.venv/`); contributors MUST
  NOT rely on globally installed packages.
- **Formatting and linting**: contributors SHOULD run a formatter and linter (for example `ruff`
  or `black`) and a type checker (for example `mypy`) before submitting; if the project adopts a
  specific tool, its configuration MUST live in `pyproject.toml` and its checks MUST pass.
- **Error handling**: user-facing failures raise `WorkflowError`; programmer errors (bad
  invariants) MAY raise built-in exceptions and MUST NOT be swallowed.
- **Security**: secrets, tokens, and absolute user paths MUST NOT be written into generated
  files or logs; file writes MUST be confined to the target project or intended user config dir.

## Development Workflow & Quality Gates

- Every change MUST be made on a branch and merged through a reviewed pull request.
- Before requesting review, the author MUST run the full test suite locally and confirm it
  passes; any configured linter and type checker MUST also pass.
- Reviewers MUST verify: tests accompany behavior changes, the Core Principles are respected,
  `README.md` and `docs/` are updated for any user-visible change, and no new dependency was
  added without justification.
- User-visible changes MUST bump `awd_builder.__version__` following Semantic Versioning:
  MAJOR for breaking CLI/plan/output changes, MINOR for backward-compatible features, PATCH for
  fixes.
- Commit messages SHOULD use Conventional Commits (`feat:`, `fix:`, `docs:`, `test:`,
  `refactor:`, `chore:`).
- Complexity (new abstractions, new modules, new dependencies) MUST be justified in the pull
  request by a concrete present need, not speculative future use (YAGNI).

## Governance

This constitution supersedes other development practices for this repository. Where it conflicts
with convenience, the constitution wins until amended.

- **Amendments**: proposed via pull request that edits this file, states the rationale, updates
  the Sync Impact Report, and describes any required migration of existing code or tests.
  Amendments require approval from a maintainer.
- **Versioning policy**: the constitution uses Semantic Versioning. MAJOR: backward-incompatible
  removal or redefinition of a principle; MINOR: a new principle/section or materially expanded
  guidance; PATCH: clarifications, wording, and typo fixes.
- **Compliance review**: every pull request review MUST check conformance with the Core
  Principles; deviations MUST be explicitly justified in the pull request and recorded as
  follow-up work if temporary. Maintainers SHOULD review the constitution against the codebase
  at each MINOR or MAJOR release of `awd-builder`.
- **Guidance**: runtime development guidance lives in `README.md` and `docs/architecture.md`.

**Version**: 1.1.0 | **Ratified**: 2026-12-02 | **Last Amended**: 2026-12-02
