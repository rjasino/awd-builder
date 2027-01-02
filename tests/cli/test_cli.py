import unittest
from contextlib import redirect_stderr
from io import StringIO
from unittest.mock import patch

from awd_builder.cli import build_parser, main


class CliDefaultTargetTests(unittest.TestCase):
    def test_scaffold_app_and_evals_default_to_current_directory(self):
        parser = build_parser()
        commands = (
            ["scaffold", "init"],
            ["scaffold", "run"],
            ["app", "init"],
            ["app", "run"],
            ["enhance", "--file", ".agents/agents/planner.md", "--instructions", "docs/plan.md"],
            ["evals", "init"],
            ["evals", "run", "--harness", "opencode"],
            ["evals", "diagnose"],
            ["sync"],
            ["sync", "--reset", "--dry-run"],
            ["overrides", "--harness", "opencode", "--agent", "planner"],
        )
        for command in commands:
            with self.subTest(command=command):
                self.assertEqual(parser.parse_args(command).path, ".")

    def test_sync_and_enhance_accept_an_explicit_project_path(self):
        parser = build_parser()
        self.assertEqual(parser.parse_args(["sync", "my-project"]).path, "my-project")
        self.assertEqual(
            parser.parse_args(
                [
                    "enhance",
                    "my-project",
                    "--file",
                    ".agents/agents/planner.md",
                    "--instructions",
                    "docs/plan.md",
                ]
            ).path,
            "my-project",
        )

    def test_legacy_evals_path_invocation_maps_to_run(self):
        captured = []
        with patch("awd_builder.evals.run", side_effect=lambda args: captured.append(args) or 0):
            self.assertEqual(main(["evals", "my-project", "--harness", "opencode", "--dry-run"]), 0)

        self.assertEqual(captured[0].path, "my-project")

        self.assertTrue(captured[0].dry_run)
        self.assertEqual(captured[0].harness, ["opencode"])

    def test_evals_run_requires_an_explicit_harness(self):
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
            build_parser().parse_args(["evals", "run"])
        args = build_parser().parse_args(["evals", "run", "--harness", "codex"])
        self.assertEqual(args.harness, ["codex"])
        args = build_parser().parse_args(["evals", "run", "--harness", "antigravity"])
        self.assertEqual(args.harness, ["antigravity"])
        args = build_parser().parse_args(["evals", "run", "--all-harnesses"])
        self.assertTrue(args.all_harnesses)

    def test_evals_diagnose_is_not_rewritten_as_legacy_run(self):
        captured = []
        with patch("awd_builder.evals.diagnose", side_effect=lambda args: captured.append(args) or 0):
            self.assertEqual(main(["evals", "diagnose", "my-project"]), 0)

        self.assertEqual(captured[0].path, "my-project")

    def test_evals_compare_and_promote_are_not_rewritten_as_legacy_run(self):
        compared = []
        with patch("awd_builder.evals.compare", side_effect=lambda args: compared.append(args) or 0):
            self.assertEqual(main(["evals", "compare", "my-project"]), 0)
        self.assertEqual(compared[0].path, "my-project")

        promoted = []
        with patch("awd_builder.evals.promote", side_effect=lambda args: promoted.append(args) or 0):
            self.assertEqual(main(["evals", "promote", "fresh-1"]), 0)
            self.assertEqual(main(["evals", "promote", "--path", "my-project", "fresh-1", "fresh-2"]), 0)
        self.assertEqual(promoted[0].path, ".")
        self.assertEqual(promoted[0].ids, ["fresh-1"])
        self.assertEqual(promoted[1].path, "my-project")
        self.assertEqual(promoted[1].ids, ["fresh-1", "fresh-2"])

    def test_app_run_install_uv_flag(self):
        parser = build_parser()
        self.assertFalse(parser.parse_args(["app", "run"]).install_uv)
        self.assertTrue(parser.parse_args(["app", "run", "--install-uv"]).install_uv)


if __name__ == "__main__":
    unittest.main()
