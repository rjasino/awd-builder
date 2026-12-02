"""Backward-compatible re-export shim for awd_builder.switch.

Deprecated: import from awd_builder.cli.commands.switch instead.
"""

from .cli.commands.switch import register, run

__all__ = ["register", "run"]
