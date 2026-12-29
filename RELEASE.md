# Releasing `awd-builder` to PyPI

This guide documents the end-to-end release and deployment process for `awd-builder`:

1. Develop on a branch → open a PR to `main` → run code review & fix loop.
2. Merge to `main` → [`.github/workflows/ci-release.yml`](.github/workflows/ci-release.yml) runs lint/tests and automatically creates a tag and GitHub Release **if `v<version>` does not exist yet**.
3. Manually trigger [`.github/workflows/publish.yml`](.github/workflows/publish.yml) against the release tag to deploy to **TestPyPI** first, verify, and then deploy to **PyPI** (both via **Trusted Publishing / OIDC**).

---

## Project Packaging Overview

| Field | Value |
| --- | --- |
| Package name | `awd-builder` |
| Console script | `awd-builder = "awd_builder.cli:main"` |
| Build backend | `setuptools>=77`, `wheel` |
| Version source | `src/awd_builder/__init__.py` (`__version__`) |
| Current version | `0.6.0rc1` |
| License | `MIT` ([LICENSE](LICENSE)) |
| Repository | `https://github.com/rjasino/awd-builder` |
| Python support | `>=3.12` |
| Local `.venv` tool | `uv` (`pip` may or may not be present; prefer `uv pip`) |

---

## 1. One-Time Setup

### 1.1 PyPI & TestPyPI Accounts
1. Ensure **2FA** is enabled on your PyPI account (<https://pypi.org/manage/account/>).
2. Confirm `awd-builder` is available at <https://pypi.org/project/awd-builder/>.
3. *(Optional)* Create a separate account at <https://test.pypi.org/> for staging/dry-run testing.

### 1.2 Configure Trusted Publishing (OIDC)
Trusted Publishing lets GitHub Actions publish without storing API tokens in GitHub Secrets. Because **PyPI and TestPyPI are completely separate services**, register a publisher on each one.

1. **Production PyPI** — go to <https://pypi.org/manage/account/publishing/> (or **Manage → Publishing** once the project exists) and add a publisher:
   - **PyPI Project Name:** `awd-builder`
   - **Owner:** `rjasino`
   - **Repository name:** `awd-builder`
   - **Workflow name:** `publish.yml`
   - **Environment name:** `pypi`
2. **TestPyPI** (no API token required) — repeat on <https://test.pypi.org/manage/account/publishing/> with:
   - **PyPI Project Name:** `awd-builder`
   - **Owner:** `rjasino`
   - **Repository name:** `awd-builder`
   - **Workflow name:** `publish.yml`
   - **Environment name:** `testpypi`

### 1.3 Create GitHub Environments
In GitHub: **Settings → Environments → New environment**:
1. Create `pypi`.
   - *(Recommended)* Enable **Required reviewers** for an extra approval gate before publishing.
   - *(Recommended)* Restrict deployment branches/tags to release tags (e.g., `v*`).
2. Create `testpypi` for staging deployments.

### 1.4 Verify GitHub Actions Permissions
In GitHub: **Settings → Actions → General → Workflow permissions**:
- `ci-release.yml` declares `permissions: contents: write` on the `create-release` job so it can push tags and create GitHub Releases using `GITHUB_TOKEN`. Ensure the repository allows Actions to create/write contents.

---

## 2. Versioning Rules

- **Single source of truth:** Update `__version__` in `src/awd_builder/__init__.py`.
- **PEP 440 compliance:** PyPI requires PEP 440 versions:
  - Stable: `0.5.4`, `0.6.0`, `1.0.0`
  - Pre-release: `0.6.0a1`, `0.6.0b1`, `0.6.0rc1` (auto-marked as pre-release on GitHub)
  - Note: Existing tag `v0.6.0-alpha` is **not** PEP 440 compliant; use `v0.6.0a1` for future pre-releases.
- **Immutability:** PyPI and TestPyPI never allow re-uploading or overwriting an existing version number.
- **Non-release PRs:** If you merge a PR to `main` without bumping `__version__`, `ci-release.yml` detects that tag `v<version>` already exists and skips release creation cleanly.
- **Existing `v0.5.4` tag:** `v0.5.4` already exists as a git tag in this repository. To trigger a new automatic release on merge, bump `__version__` (e.g., to `0.5.5` or `0.6.0`).

---

## 3. Local Pre-Release Verification

Because `.venv` is managed with `uv`, use `uv` commands in PowerShell:

```powershell
.venv\Scripts\activate

# Install dev tools (ruff, build) and twine
uv pip install -e ".[dev]" twine

# Lint and test
ruff check .
python -m unittest discover -s tests -t .
# Or with pytest (without installing permanently):
uv run --with pytest pytest

# Build sdist and wheel, then validate metadata & README
python -m build
twine check dist/*
```

Alternative without installing `build` or `twine` into `.venv`:
```powershell
uv build
uvx twine check dist/*
```

Smoke-test the built wheel:
```powershell
uvx --from dist/awd_builder-0.6.0rc1-py3-none-any.whl awd-builder --help
```

*(Clean old artifacts before rebuilding: `Remove-Item -Recurse -Force dist, build`.)*

---

## 4. Automated Workflows

### 4.1 [`.github/workflows/ci-release.yml`](.github/workflows/ci-release.yml)
- **On PR to `main`:** Runs `ruff check .` and unit tests.
- **On merge (push) to `main`:**
  1. Runs `ruff check .` and unit tests.
  2. Reads `__version__` from `src/awd_builder/__init__.py`.
  3. If tag `v<version>` does **not** exist yet, pushes the tag and creates a GitHub Release with auto-generated notes (marking `a`/`b`/`rc`/`dev` versions as pre-releases).
  4. If tag `v<version>` **already exists**, skips release creation without failing.

### 4.2 [`.github/workflows/publish.yml`](.github/workflows/publish.yml)
- **Manual trigger only** (`workflow_dispatch`) with input `repository`: `testpypi` or `pypi`.
- Always target a **release tag** (e.g., `v0.6.0rc1`) so you publish the exact released commit even if newer PRs were merged to `main`.
- When run on a tag, verifies `tag == v<__version__>` before building and publishing.
- Runs `ruff check .`, unit tests, `python -m build`, `twine check dist/*`, and publishes via `pypa/gh-action-pypi-publish@release/v1`.

> **Note:** Running CI on `ubuntu-latest` also executes symlink tests cleanly (on Windows without Developer Mode, symlink tests fail with permission errors).

---

## 5. Standard Release & Deployment Checklist

1. **Bump version** (when cutting a release) in `src/awd_builder/__init__.py` on your feature/release branch.
2. **Open a PR to `main`**, wait for `CI & Auto Release` (`Lint & Test`) to pass, complete code review and fixes.
3. **Merge the PR to `main`.**
   - `ci-release.yml` automatically creates tag `v0.6.0rc1` and the GitHub Release (with release notes).
4. **Deploy to TestPyPI** (manual trigger against the tag):
   ```powershell
   gh workflow run publish.yml --ref v0.6.0rc1 -f repository=testpypi
   gh run watch
   ```
   *(Or via GitHub UI: **Actions → Publish to PyPI → Run workflow**, select branch/tag `v0.6.0rc1` and repository `testpypi`.)*
5. **Verify the TestPyPI install locally** (`--index-strategy unsafe-best-match` lets `uv` check both indexes instead of stopping at the first one that contains `awd-builder`, while PyPI still resolves dependencies like `PyYAML`; drop `--prerelease=allow` for stable releases):
   ```powershell
   uvx --prerelease=allow --index-strategy unsafe-best-match --default-index https://pypi.org/simple/ --index https://test.pypi.org/simple/ awd-builder==0.6.0rc1 --help
   ```
   *(For a stable release like `0.6.1`, use `uvx --index-strategy unsafe-best-match --default-index https://pypi.org/simple/ --index https://test.pypi.org/simple/ awd-builder==0.6.1 --version`.)*
6. **Deploy to Production PyPI** (manual trigger against the same tag):
   ```powershell
   gh workflow run publish.yml --ref v0.6.0rc1 -f repository=pypi
   gh run watch
   ```
   *(Approve the `pypi` environment gate in GitHub Actions if required reviewers are enabled.)*
7. **Verify the release** on <https://pypi.org/project/awd-builder/>.

---

## 6. Manual Local Upload Fallback (Optional)

If you ever need to upload directly from your machine:

1. Create an API token on PyPI (or TestPyPI).
   - Use an **entire account** token only for the first upload of a new project; afterwards, replace it with a **project-scoped** token.
2. Upload with `twine` (username: `__token__`, password: `<your-api-token>`):
   ```powershell
   # TestPyPI
   twine upload --repository testpypi dist/*

   # Production PyPI
   twine upload dist/*
   ```
   Or with `uv`:
   ```powershell
   uv publish --token <your-api-token>
   ```

---

## 7. Post-Release Verification & Installing

Once published, `awd-builder` can be installed or run with `uv`, `uvx`, or `pip`:

```powershell
# Run without installing
uvx awd-builder --help
uvx --prerelease=allow awd-builder@0.6.0rc1 --help

# Install globally as a CLI tool
uv tool install awd-builder
uv tool upgrade awd-builder

# Add to a Python project
uv add awd-builder

# Classic pip install
pip install awd-builder
```

For **pre-releases** (e.g., `0.6.0a1`):
```powershell
uvx --prerelease=allow awd-builder --help
uv tool install --prerelease=allow awd-builder
```
