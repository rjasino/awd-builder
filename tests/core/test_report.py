"""Unit tests for the core Reporter."""

from __future__ import annotations

import io
import unittest

from awd_builder.core.report import Reporter, get_reporter, use_reporter


class ReporterTests(unittest.TestCase):
    def test_info_writes_to_stdout(self) -> None:
        out, err = io.StringIO(), io.StringIO()
        reporter = Reporter(stdout=out, stderr=err)
        reporter.info("hello world")
        self.assertEqual(out.getvalue(), "hello world\n")
        self.assertEqual(err.getvalue(), "")

    def test_warn_writes_to_stderr(self) -> None:
        out, err = io.StringIO(), io.StringIO()
        reporter = Reporter(stdout=out, stderr=err)
        reporter.warn("something drifted")
        self.assertEqual(out.getvalue(), "")
        self.assertEqual(err.getvalue(), "warning: something drifted\n")

    def test_step_writes_formatted_header_to_stdout(self) -> None:
        out, err = io.StringIO(), io.StringIO()
        reporter = Reporter(stdout=out, stderr=err)
        reporter.step("Sync harnesses")
        self.assertEqual(out.getvalue(), "\n== Sync harnesses\n")
        self.assertEqual(err.getvalue(), "")

    def test_quiet_mode_suppresses_all_output(self) -> None:
        out, err = io.StringIO(), io.StringIO()
        reporter = Reporter(quiet=True, stdout=out, stderr=err)
        reporter.info("hidden info")
        reporter.warn("hidden warning")
        reporter.step("hidden step")
        self.assertEqual(out.getvalue(), "")
        self.assertEqual(err.getvalue(), "")

    def test_use_reporter_scopes_active_reporter(self) -> None:
        original = get_reporter()
        quiet = Reporter(quiet=True)
        with use_reporter(quiet) as active:
            self.assertIs(active, quiet)
            self.assertIs(get_reporter(), quiet)
        self.assertIs(get_reporter(), original)


if __name__ == "__main__":
    unittest.main()
