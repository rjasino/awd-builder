"""Tests for optional sop_step recording in run traces."""

import tempfile
import unittest
from pathlib import Path

from awd_builder.core.trace import append_trace_event, load_trace_events


class TraceSopTests(unittest.TestCase):
    def test_append_trace_event_records_optional_sop_step(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            append_trace_event(
                root,
                route="agent/refund-reviewer",
                status="escalated",
                harness="claude-code",
                sop_step="approve-payout",
                notes="Missing invoice",
            )
            events = load_trace_events(root)
            self.assertEqual(len(events), 1)
            self.assertEqual(events[0]["sop_step"], "approve-payout")


if __name__ == "__main__":
    unittest.main()
