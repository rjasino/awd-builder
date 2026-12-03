"""Backward-compatible re-export shim for awd_builder.enhance.

Deprecated: import from awd_builder.sync.enhance and awd_builder.cli.commands.enhance instead.
"""

from .cli.commands.enhance import register, run
from .sync.enhance import (
    CANONICAL_ROOTS,
    ENHANCE_TIMEOUT,
    LEGACY_TO_CANONICAL,
    build_enhance_prompt as _build_prompt,
    canonical_target as _canonical_target,
    enhance_component,
)

__all__ = [
    "CANONICAL_ROOTS",
    "ENHANCE_TIMEOUT",
    "LEGACY_TO_CANONICAL",
    "_build_prompt",
    "_canonical_target",
    "enhance_component",
    "register",
    "run",
]
