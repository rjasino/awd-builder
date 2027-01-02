import json
import unittest

from awd_builder.evals.traces import detect_route_from_output


class TraceDetectionTests(unittest.TestCase):
    def test_plain_text_falls_back_to_self_report(self):
        result = detect_route_from_output("opencode", "ROUTE: skill/triage\n", {})
        self.assertEqual(result["actual"], "skill/triage")
        self.assertEqual(result["reported_route"], "skill/triage")
        self.assertIsNone(result["trace_route"])
        self.assertEqual(result["detection_source"], "self-report")
        self.assertFalse(result["mismatch_flagged"])

    def test_no_route_or_trace_returns_none(self):
        result = detect_route_from_output("claude-code", "I am not sure what to do.", {})
        self.assertIsNone(result["actual"])
        self.assertIsNone(result["reported_route"])
        self.assertIsNone(result["trace_route"])
        self.assertEqual(result["detection_source"], "none")
        self.assertFalse(result["mismatch_flagged"])

    def test_antigravity_stream_json_prefers_trace_and_flags_mismatch(self):
        events = [
            {"event": "tool_call", "name": "skill", "arguments": {"name": "awd-agent-reviewer"}},
            {"event": "assistant", "message": {"content": "ROUTE: skill/triage"}},
        ]
        stdout = "\n".join(json.dumps(e) for e in events)
        result = detect_route_from_output(
            "antigravity",
            stdout,
            {"skill/awd-agent-reviewer": "agent/reviewer"},
        )
        self.assertEqual(result["actual"], "agent/reviewer")
        self.assertEqual(result["trace_route"], "agent/reviewer")
        self.assertEqual(result["reported_route"], "skill/triage")
        self.assertEqual(result["detection_source"], "trace")
        self.assertTrue(result["mismatch_flagged"])
        self.assertIn("skill/awd-agent-reviewer", result["observed_calls"])

    def test_claude_code_json_tool_use_extracts_skill(self):
        stdout = json.dumps({
            "type": "assistant",
            "tool_use": [{"name": "Skill", "input": {"skill": "order-status"}}],
            "text": "ROUTE: skill/order-status",
        })
        result = detect_route_from_output("claude-code", stdout, {})
        self.assertEqual(result["actual"], "skill/order-status")
        self.assertEqual(result["detection_source"], "trace")
        self.assertFalse(result["mismatch_flagged"])

    def test_opencode_and_codex_json_events(self):
        opencode_stdout = json.dumps({
            "event": "tool.call",
            "tool": "command",
            "input": {"command": "deploy"},
        })
        res_oc = detect_route_from_output("opencode", opencode_stdout, {})
        self.assertEqual(res_oc["actual"], "command/deploy")
        self.assertEqual(res_oc["detection_source"], "trace")

        codex_stdout = json.dumps({
            "type": "item.completed",
            "item": {"type": "function_call", "name": "invoke_skill", "arguments": {"skill": "refunds"}},
        })
        res_cx = detect_route_from_output("codex", codex_stdout, {})
        self.assertEqual(res_cx["actual"], "skill/refunds")
        self.assertEqual(res_cx["detection_source"], "trace")


if __name__ == "__main__":
    unittest.main()
