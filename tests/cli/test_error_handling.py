"""Characterization and regression tests for centralized CLI WorkflowError handling."""

from __future__ import annotations

import io
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest import mock

from awd_builder.cli.main import main
from awd_builder.core.errors import WorkflowError


class CliErrorHandlingTests(unittest.TestCase):
    def test_commands_report_workflow_error_with_exit_code_2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            cases = [
                ("sync", ["sync", str(project)]),
                ("switch", ["switch", "opencode", str(project)]),
                ("scaffold", ["scaffold", "run", str(project)]),
                ("app", ["app", "run", str(project)]),
                ("blueprint", ["blueprint", "sync", str(project)]),
                ("enhance", ["enhance", str(project), "--request", "update"]),
                ("evals", ["evals", "init", str(project)]),
            ]
            for name, argv in cases:
                with self.subTest(command=name):
                    stderr = io.StringIO()
                    with redirect_stderr(stderr):
                        code = main(argv)
                    self.assertEqual(code, 2, f"{name} returned {code}, stderr={stderr.getvalue()!r}")
                    self.assertTrue(
                        stderr.getvalue().startswith("error: "),
                        f"{name} stderr did not start with 'error: ': {stderr.getvalue()!r}",
                    )

    def test_unexpected_exception_is_not_swallowed(self) -> None:
        with mock.patch(
            "awd_builder.cli.commands.sync.resolve_plan_file",
            side_effect=RuntimeError("boom"),
        ):
            with self.assertRaisesRegex(RuntimeError, "boom"):
                main(["sync", "."])

    def test_workflow_error_from_command_caught_by_main(self) -> None:
        with mock.patch(
            "awd_builder.cli.commands.sync.run",
            side_effect=WorkflowError("synthetic failure"),
        ):
            stderr = io.StringIO()
            with redirect_stderr(stderr):
                code = main(["sync", "."])
            self.assertEqual(code, 2)
            self.assertEqual(stderr.getvalue().strip(), "error: synthetic failure")


if __name__ == "__main__":
    unittest.main()
