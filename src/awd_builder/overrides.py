"""Backward-compatible re-export shim for awd_builder.overrides.

Deprecated: import from awd_builder.sync.overrides and awd_builder.cli.commands.overrides instead.
"""

from .cli.commands.overrides import init, register
from .sync.overrides import (
    HARNESS_HINTS,
    init_agent_override,
)
from .sync.overrides import find_canonical_agent as _find_agent

__all__ = [
    "HARNESS_HINTS",
    "_find_agent",
    "init",
    "init_agent_override",
    "register",
]
