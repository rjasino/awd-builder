"""Locate and validate external skills produced by the installer."""

import os
from pathlib import Path

from ..core.errors import WorkflowError


def locate_staged_skill(staging_root: Path, skill: str, preferred_dir: str) -> Path | None:
    """Locate an external skill directory produced by `npx skills add` inside staging_root."""
    candidates = [
        staging_root / preferred_dir / skill,
        staging_root / ".agents/skills" / skill,
        staging_root / ".claude/skills" / skill,
        staging_root / ".opencode/skills" / skill,
        staging_root / ".cursor/skills" / skill,
    ]
    for candidate in candidates:
        if candidate.is_dir():
            return candidate
    for match in sorted(staging_root.rglob(skill)):
        if match.is_dir():
            return match
    return None


def validate_staged_skill(staging_root: Path, staged_skill: Path) -> None:
    """Reject staged skill symlinks so copies cannot read outside the staging tree."""
    try:
        relative = staged_skill.relative_to(staging_root)
    except ValueError as error:
        raise WorkflowError(f"staged skill escapes temporary directory: {staged_skill}") from error

    current = staging_root
    if current.is_symlink():
        raise WorkflowError(f"staged skill path contains a symlink: {current}")
    for part in relative.parts:
        current /= part
        if current.is_symlink():
            raise WorkflowError(f"staged skill path contains a symlink: {current}")

    for root, dirs, files in os.walk(staged_skill, followlinks=False):
        for name in (*dirs, *files):
            entry = Path(root) / name
            if entry.is_symlink():
                raise WorkflowError(f"staged skill contains a symlink: {entry}")
