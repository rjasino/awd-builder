"""Single user-facing reporter for info, warning, and step messages."""

from __future__ import annotations

import sys
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import TextIO


class Reporter:
    """Emit user-facing progress and diagnostic messages with optional quiet mode."""

    def __init__(
        self,
        *,
        quiet: bool = False,
        stdout: TextIO | None = None,
        stderr: TextIO | None = None,
    ) -> None:
        self.quiet = quiet
        self._stdout = stdout
        self._stderr = stderr

    def info(self, msg: str = "", *, end: str = "\n", flush: bool = False) -> None:
        """Write an informational message to stdout unless quiet."""
        if self.quiet:
            return
        stream = self._stdout if self._stdout is not None else sys.stdout
        print(msg, end=end, file=stream, flush=flush)

    def warn(self, msg: str) -> None:
        """Write a warning message to stderr unless quiet."""
        if self.quiet:
            return
        stream = self._stderr if self._stderr is not None else sys.stderr
        print(f"warning: {msg}", file=stream)

    def step(self, title: str) -> None:
        """Write a formatted step header to stdout unless quiet."""
        if self.quiet:
            return
        stream = self._stdout if self._stdout is not None else sys.stdout
        print(f"\n== {title}", file=stream)


DEFAULT_REPORTER = Reporter()
_ACTIVE_REPORTER: ContextVar[Reporter] = ContextVar("awd_builder_reporter", default=DEFAULT_REPORTER)


def get_reporter() -> Reporter:
    """Return the currently active Reporter."""
    return _ACTIVE_REPORTER.get()


@contextmanager
def use_reporter(reporter: Reporter) -> Iterator[Reporter]:
    """Temporarily set the active Reporter within a context."""
    token = _ACTIVE_REPORTER.set(reporter)
    try:
        yield reporter
    finally:
        _ACTIVE_REPORTER.reset(token)
