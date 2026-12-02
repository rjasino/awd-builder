"""Sync manifest tracking and safe output path resolution."""

import hashlib
import json
from pathlib import Path, PureWindowsPath

from ..core.errors import WorkflowError

SYNC_MANIFEST = Path(".awd-builder/sync-manifest.json")


def digest(data):
    """Return SHA-256 hex digest of bytes."""
    return hashlib.sha256(data).hexdigest()


def load_manifest(path):
    """Load the sync manifest file mapping relative paths to SHA-256 digests."""
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise WorkflowError(f"could not read sync manifest {path}: {error}") from error
    if not isinstance(data, dict) or not isinstance(data.get("files", {}), dict):
        raise WorkflowError(f"invalid sync manifest: {path}")
    return data.get("files", {})


def manifest_outputs(target, files):
    """Return safe paths recorded as generated outputs in a sync manifest."""
    target = Path(target).resolve()
    outputs = []
    for relative in files:
        if not isinstance(relative, str):
            raise WorkflowError("invalid sync manifest: output paths must be strings")
        portable = relative.replace("\\", "/")
        windows_path = PureWindowsPath(relative)
        path = Path(portable)
        if (
            not portable
            or path.is_absolute()
            or windows_path.is_absolute()
            or windows_path.drive
            or ".." in path.parts
            or path.as_posix() == SYNC_MANIFEST.as_posix()
        ):
            raise WorkflowError(f"invalid sync manifest output path: {relative!r}")

        destination = target / path
        try:
            destination.resolve().relative_to(target)
        except (OSError, RuntimeError, ValueError) as error:
            raise WorkflowError(f"unsafe sync manifest output path: {relative!r}") from error
        if destination.exists() and destination.is_dir() and not destination.is_symlink():
            raise WorkflowError(
                f"sync reset only removes files, but manifest path is a directory: {destination}"
            )
        outputs.append((path.as_posix(), destination))
    return outputs


def adopt_existing_files(target, relative_paths):
    """Mark legacy outputs as managed after their contents are imported canonically."""
    target = Path(target)
    manifest_path = target / SYNC_MANIFEST
    files = load_manifest(manifest_path)
    updated = dict(files)
    for relative in relative_paths:
        path = target / relative
        if path.is_file():
            updated[Path(relative).as_posix()] = digest(path.read_bytes())
    if updated == files:
        return
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps({"version": 1, "files": updated}, indent=2) + "\n", encoding="utf-8")
