"""Tests for lightweight JSONL run trace (`awd-builder runs`)."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from awd_builder.cli import main
from awd_builder.core.errors import WorkflowError
from awd_builder.core.trace import append_trace_event, load_trace_events, summarize_trace_events


class TraceTests(unittest.TestCase):
    def test_append_load_and_summarize_trace_events(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            append_trace_event(
                target,
                route="agent/triage",
                status="pass",
                harness="claude-code",
                model="sonnet",
                scripts_called=["check-payment"],
            )
            append_trace_event(
                target,
                route="command/process",
                status="blocked",
                harness="codex",
                notes="unpaid order",
            )
            events = load_trace_events(target)
            self.assertEqual(len(events), 2)
            summary = summarize_trace_events(events)
            self.assertEqual(summary["total"], 2)
            self.assertEqual(summary["by_status"], {"pass": 1, "blocked": 1})
            self.assertEqual(len(summary["recent_failures"]), 1)
            self.assertEqual(summary["recent_failures"][0]["notes"], "unpaid order")

    def test_append_trace_rejects_invalid_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(WorkflowError):
                append_trace_event(Path(tmp), route="agent/triage", status="unknown")

    def test_cli_runs_log_and_summary_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = main([
                    "runs",
                    "log",
                    tmp,
                    "--route",
                    "agent/triage",
                    "--status",
                    "escalated",
                    "--harness",
                    "opencode",
                    "--notes",
                    "awaiting manager approval",
                ])
            self.assertEqual(code, 0)

            out = io.StringIO()
            with redirect_stdout(out):
                code2 = main(["runs", "summary", tmp, "--json"])
            self.assertEqual(code2, 0)
            payload = json.loads(out.getvalue())
            self.assertEqual(payload["total"], 1)
            self.assertEqual(payload["by_status"], {"escalated": 1})
            self.assertEqual(payload["by_harness"], {"opencode": 1})


if __name__ == "__main__":
    unittest.main()
