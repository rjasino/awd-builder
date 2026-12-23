"""Golden-output tests asserting byte-identical sync output across all harnesses."""

import tempfile
import unittest
from pathlib import Path

from awd_builder.core.constants import WORKFLOW_HARNESS_NAMES
from awd_builder.sync import build_outputs

GOLDEN_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "golden"

SAMPLE_AGENT = "---\ndescription: Plans work clearly\n---\n\n# Planner\n\nPlan carefully.\n"
SAMPLE_COMMAND = "---\ndescription: Reviews code changes\n---\n\nReview the diff.\n"
SAMPLE_SKILL = "---\nname: my-skill\ndescription: Helpful skill\n---\n\n# My Skill\n\nUse this skill.\n"


class GoldenOutputTests(unittest.TestCase):
    def test_sync_outputs_match_golden_fixtures_for_all_harnesses(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            (target / ".awd-builder/canonical/agents").mkdir(parents=True)
            (target / ".awd-builder/canonical/commands").mkdir(parents=True)
            (target / ".awd-builder/canonical/skills/my-skill").mkdir(parents=True)
            (target / ".awd-builder/canonical/agents/planner.md").write_text(
                SAMPLE_AGENT, encoding="utf-8"
            )
            (target / ".awd-builder/canonical/commands/review.md").write_text(
                SAMPLE_COMMAND, encoding="utf-8"
            )
            (target / ".awd-builder/canonical/skills/my-skill/SKILL.md").write_text(
                SAMPLE_SKILL, encoding="utf-8"
            )

            for harness in WORKFLOW_HARNESS_NAMES:
                with self.subTest(harness=harness):
                    outputs, _ = build_outputs(
                        target, [harness], active_agents_harness=harness
                    )
                    h_dir = GOLDEN_DIR / harness
                    expected = {
                        p.relative_to(h_dir): p.read_bytes()
                        for p in h_dir.rglob("*")
                        if p.is_file()
                    }
                    self.assertEqual(set(outputs.keys()), set(expected.keys()))
                    for rel, data in outputs.items():
                        self.assertEqual(
                            data.replace(b"\r\n", b"\n"),
                            expected[rel].replace(b"\r\n", b"\n"),
                            f"mismatch for {harness}: {rel}",
                        )


if __name__ == "__main__":
    unittest.main()
