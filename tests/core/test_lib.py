import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from awd_builder.core.errors import WorkflowError  # noqa: E402
from awd_builder.core.fs import ensure_gitignore_rules  # noqa: E402
from awd_builder.core.process import run_agent, validate_eval_harness_installed  # noqa: E402


class RunAgentTests(unittest.TestCase):
    def test_eval_harness_installation_check_uses_expected_cli(self):
        for harness, cli in (
            ("opencode", "opencode"),
            ("claude-code", "claude"),
            ("codex", "codex"),
            ("antigravity", "agy"),
        ):
            with self.subTest(harness=harness), patch(
                "awd_builder.core.process.find_executable", return_value=cli
            ) as find_executable:
                self.assertEqual(validate_eval_harness_installed(harness), cli)
                find_executable.assert_called_once_with(cli)

    def test_eval_harness_installation_check_reports_missing_cli(self):
        with patch(
            "awd_builder.core.process.find_executable",
            side_effect=WorkflowError("'codex' was not found on PATH"),
        ):
            with self.assertRaisesRegex(WorkflowError, "codex.*installed.*PATH"):
                validate_eval_harness_installed("codex")

    def test_codex_eval_uses_read_only_non_interactive_exec(self):
        prompt = "ROUTE: agent/planner"
        cwd = Path.cwd()
        with patch("awd_builder.core.process.find_executable", return_value="codex"), \
                patch("awd_builder.core.process.run", return_value=(0, "ROUTE: agent/planner", "")) as run:
            result = run_agent("codex", prompt, cwd, write=False, timeout=30, model=None)

        self.assertEqual(result, (0, "ROUTE: agent/planner", ""))
        args, actual_cwd, stdin_options, timeout = run.call_args[0]
        self.assertEqual(args[:2], ["codex", "exec"])
        self.assertEqual(args[2:6], [
            "--sandbox",
            "read-only",
            "--ephemeral",
            "--skip-git-repo-check",
        ])
        self.assertEqual(args[-1], "-")
        self.assertEqual(actual_cwd, cwd)
        self.assertEqual(stdin_options, {"input": prompt})
        self.assertEqual(timeout, 30)

    def test_run_agent_raises_on_unknown_tool(self):
        with self.assertRaisesRegex(WorkflowError, "unknown tool"):
            run_agent("unknown-tool", "hi", Path.cwd(), write=False, timeout=30)

    def test_opencode_automation_uses_builtin_build_agent(self):
        with patch("awd_builder.core.process.find_executable", return_value="opencode"), \
                patch("awd_builder.core.process.run", return_value=(0, "done", "")) as run:
            result = run_agent(
                "opencode",
                "Create the routing eval file.",
                Path.cwd(),
                write=True,
                timeout=30,
                model="opencode-go/model",
            )

        self.assertEqual(result, (0, "done", ""))
        args = run.call_args[0][0]
        self.assertEqual(args[:4], ["opencode", "run", "--agent", "build"])
        self.assertIn("--auto", args)
        self.assertIn("--model", args)

    def test_codex_generator_uses_workspace_write_sandbox_and_stdin_prompt(self):
        prompt = "Write the canonical workflow file."
        cwd = Path.cwd()
        with patch("awd_builder.core.process.find_executable", return_value="codex"), \
                patch("awd_builder.core.process.run", return_value=(0, "done", "")) as run:
            result = run_agent(
                "codex",
                prompt,
                cwd,
                write=True,
                timeout=30,
                model="gpt-example",
            )

        self.assertEqual(result, (0, "done", ""))
        args, actual_cwd, stdin_options, timeout = run.call_args[0]
        self.assertEqual(args[:3], ["codex", "exec", "--sandbox"])
        self.assertIn("workspace-write", args)
        self.assertIn("--skip-git-repo-check", args)
        self.assertIn("--ephemeral", args)
        self.assertEqual(args[-1], "-")
        self.assertEqual(actual_cwd, cwd)
        self.assertEqual(stdin_options, {"input": prompt})
        self.assertEqual(timeout, 30)

    def test_antigravity_generator_uses_json_output_and_extracts_response(self):
        ndjson = "\n".join(
            [
                json.dumps({"event": "init", "conversation_id": "conv-1"}),
                json.dumps({"event": "result", "result": {"status": "SUCCESS", "response": "done"}}),
            ]
        )
        with patch("awd_builder.core.process.find_executable", return_value="agy"), \
                patch(
                    "awd_builder.core.process.run",
                    return_value=(0, ndjson, ""),
                ) as run:
            result = run_agent(
                "antigravity",
                "Write the canonical workflow file.",
                Path.cwd(),
                write=True,
                timeout=30,
                model="gemini-example",
            )

        self.assertEqual(result, (0, "done", ""))
        args = run.call_args[0][0]
        stdin_options = run.call_args[0][2]
        self.assertEqual(args[:3], ["agy", "-p", ""])
        self.assertIn("--input-format", args)
        self.assertIn("--output-format", args)
        self.assertIn("stream-json", args)
        self.assertIn("--mode", args)
        self.assertIn("accept-edits", args)
        self.assertIn("--model", args)
        self.assertIn("gemini-example", args)
        self.assertEqual(
            json.loads(stdin_options["input"]),
            {"event": "user", "message": {"content": "Write the canonical workflow file."}},
        )

    def test_antigravity_read_only_run_uses_plan_mode_and_surfaces_json_errors(self):
        ndjson = json.dumps({"event": "result", "result": {"status": "ERROR", "error": "not trusted"}})
        with patch("awd_builder.core.process.find_executable", return_value="agy"), \
                patch(
                    "awd_builder.core.process.run",
                    return_value=(0, ndjson, ""),
                ) as run:
            result = run_agent(
                "antigravity",
                "Choose a route.",
                Path.cwd(),
                write=False,
                timeout=30,
                agent=None,
            )

        self.assertEqual(result, (1, "", "not trusted"))
        args = run.call_args[0][0]
        self.assertIn("plan", args)

    def test_antigravity_long_prompt_is_sent_via_stdin_not_cli_args(self):
        long_prompt = "x" * 40000
        ndjson = json.dumps({"event": "result", "result": {"status": "SUCCESS", "response": "ok"}})
        with patch("awd_builder.core.process.find_executable", return_value="agy"), \
                patch(
                    "awd_builder.core.process.run",
                    return_value=(0, ndjson, ""),
                ) as run:
            result = run_agent(
                "antigravity",
                long_prompt,
                Path.cwd(),
                write=False,
                timeout=30,
            )

        self.assertEqual(result, (0, "ok", ""))
        args = run.call_args[0][0]
        stdin_options = run.call_args[0][2]
        self.assertNotIn(long_prompt, args)
        self.assertLess(sum(len(part) for part in args), 1024)
        self.assertEqual(
            json.loads(stdin_options["input"]),
            {"event": "user", "message": {"content": long_prompt}},
        )

    def test_claude_code_invocation_is_unchanged(self):
        with patch("awd_builder.core.process.find_executable", return_value="claude"), \
                patch("awd_builder.core.process.run", return_value=(0, "done", "")) as run:
            result = run_agent(
                "claude-code",
                "Create the routing eval file.",
                Path.cwd(),
                write=True,
                timeout=30,
            )

        self.assertEqual(result, (0, "done", ""))
        args = run.call_args[0][0]
        self.assertNotIn("--agent", args)


class EnsureGitignoreRulesTests(unittest.TestCase):
    def test_creates_gitignore_when_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            changed = ensure_gitignore_rules(tmp, [("# generated", ".agents/")])
            self.assertTrue(changed)
            content = (Path(tmp) / ".gitignore").read_text(encoding="utf-8")
            self.assertEqual(content, "# generated\n.agents/\n")

    def test_handles_crlf_and_slash_deduplication_variants(self):
        with tempfile.TemporaryDirectory() as tmp:
            gitignore = Path(tmp) / ".gitignore"
            gitignore.write_bytes(b"dist/\r\n.agents\r\n/build\r\n")
            rules = [
                ("# agents", "/.agents/"),
                ("# build", "build/"),
                ("# new", ".specify/*"),
            ]
            changed = ensure_gitignore_rules(tmp, rules)
            self.assertTrue(changed)
            content = gitignore.read_text(encoding="utf-8")
            self.assertNotIn("/.agents/", content)
            self.assertNotIn("build/", content)
            self.assertIn("# new\n.specify/*\n", content)

    def test_inserts_newline_when_missing_trailing_newline_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            gitignore = Path(tmp) / ".gitignore"
            gitignore.write_text("node_modules", encoding="utf-8")
            first = ensure_gitignore_rules(tmp, [("# cache", ".cache/")])
            second = ensure_gitignore_rules(tmp, [("# cache", ".cache/")])
            self.assertTrue(first)
            self.assertFalse(second)
            self.assertEqual(
                gitignore.read_text(encoding="utf-8"),
                "node_modules\n# cache\n.cache/\n",
            )


if __name__ == "__main__":
    unittest.main()
