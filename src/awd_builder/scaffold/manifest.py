"""Canonical file manifest tracking for provenance and customization protection."""

from __future__ import annotations

import difflib
import hashlib
import json
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

from ..core.constants import CANONICAL_MANIFEST
from ..core.errors import WorkflowError


def _validate_manifest_path(relative: str) -> str:
    if not isinstance(relative, str) or not relative.strip():
        raise WorkflowError("canonical manifest path must be a non-empty string")
    portable = relative.replace("\\", "/")
    posix_path = PurePosixPath(portable)
    win_path = PureWindowsPath(relative)
    path = Path(portable)
    if (
        path.is_absolute()
        or posix_path.is_absolute()
        or win_path.is_absolute()
        or win_path.drive
        or ".." in path.parts
    ):
        raise WorkflowError(f"unsafe canonical manifest path: {relative!r}")
    return posix_path.as_posix()


def load_canonical_manifest(target: Path | str) -> dict[str, Any]:
    """Load `.awd-builder/canonical-manifest.json` or return an empty v1 structure."""
    manifest_path = Path(target) / CANONICAL_MANIFEST
    if not manifest_path.exists():
        return {"version": 1, "files": {}}
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise WorkflowError(f"could not read canonical manifest {manifest_path}: {error}") from error
    if not isinstance(data, dict) or data.get("version") != 1 or not isinstance(data.get("files"), dict):
        raise WorkflowError(f"invalid canonical manifest: {manifest_path}")
    validated_files = {}
    for rel, record in data["files"].items():
        validated_files[_validate_manifest_path(rel)] = record
    return {"version": 1, "files": validated_files}


def save_canonical_manifest(target: Path | str, manifest: dict[str, Any]) -> Path:
    """Persist `.awd-builder/canonical-manifest.json`."""
    manifest_path = Path(target) / CANONICAL_MANIFEST
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest_path


def record_canonical_file(
    manifest: dict[str, Any],
    relative_path: str,
    content: bytes,
    *,
    origin: str = "generated",
    sop_steps: list[str] | tuple[str, ...] = (),
) -> None:
    """Record or update a canonical file entry in the manifest."""
    if origin not in {"generated", "manual"}:
        raise WorkflowError(f"invalid canonical file origin: {origin!r}")
    rel = _validate_manifest_path(relative_path)
    manifest.setdefault("files", {})[rel] = {
        "sha256": hashlib.sha256(content).hexdigest(),
        "origin": origin,
        "sop_steps": list(sop_steps),
    }


def check_canonical_status(target: Path | str, manifest: dict[str, Any], relative_path: str) -> str:
    """Return 'missing', 'untracked', 'manual', 'unchanged', or 'customized' for a canonical file."""
    rel = _validate_manifest_path(relative_path)
    file_path = Path(target) / rel
    if not file_path.is_file():
        return "missing"
    record = (manifest.get("files") or {}).get(rel)
    if not isinstance(record, dict):
        return "untracked"
    if record.get("origin") == "manual":
        return "manual"
    current_sha = hashlib.sha256(file_path.read_bytes()).hexdigest()
    return "unchanged" if current_sha == record.get("sha256") else "customized"


def unified_diff_text(current_text: str, proposed_text: str, relative_path: str) -> str:
    """Return a unified diff string comparing current and proposed file contents."""
    return "".join(
        difflib.unified_diff(
            current_text.splitlines(keepends=True),
            proposed_text.splitlines(keepends=True),
            fromfile=f"a/{relative_path}",
            tofile=f"b/{relative_path}",
        )
    )
