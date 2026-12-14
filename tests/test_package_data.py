"""Verify bundled non-Python assets exist and load."""

import unittest

from awd_builder.core.constants import (
    ENHANCE_COMMAND_FILE,
    ENHANCE_SKILL_DIR,
    PLAN_PRESETS,
    TRACE_SKILL_DIR,
)
from awd_builder.lib import (
    APP_PLAN_TEMPLATE,
    EVAL_CREATOR_DIR,
    MEMORY_COMMAND_FILE,
    MEMORY_SKILL_DIR,
    PLAN_TEMPLATE,
)
from awd_builder.plan.loader import load_plan


class PackageDataTests(unittest.TestCase):
    def test_bundled_assets_exist_and_are_nonempty(self):
        files = [
            PLAN_TEMPLATE,
            APP_PLAN_TEMPLATE,
            EVAL_CREATOR_DIR / "SKILL.md",
            MEMORY_SKILL_DIR / "SKILL.md",
            TRACE_SKILL_DIR / "SKILL.md",
            ENHANCE_SKILL_DIR / "SKILL.md",
            MEMORY_COMMAND_FILE,
            ENHANCE_COMMAND_FILE,
            *PLAN_PRESETS.values(),
        ]
        for path in files:
            with self.subTest(path=str(path)):
                self.assertTrue(path.is_file(), f"missing asset: {path}")
                self.assertGreater(len(path.read_text(encoding="utf-8").strip()), 0)

    def test_workflow_plan_presets_validate(self):
        for preset_name, path in PLAN_PRESETS.items():
            with self.subTest(preset=preset_name):
                plan = load_plan(path)
                self.assertIn("name", plan)


if __name__ == "__main__":
    unittest.main()
