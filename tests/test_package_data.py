"""Verify bundled non-Python assets exist and load."""

import unittest

from awd_builder.lib import (
    APP_PLAN_TEMPLATE,
    EVAL_CREATOR_DIR,
    MEMORY_COMMAND_FILE,
    MEMORY_SKILL_DIR,
    PLAN_TEMPLATE,
)


class PackageDataTests(unittest.TestCase):
    def test_bundled_assets_exist_and_are_nonempty(self):
        files = [
            PLAN_TEMPLATE,
            APP_PLAN_TEMPLATE,
            EVAL_CREATOR_DIR / "SKILL.md",
            MEMORY_SKILL_DIR / "SKILL.md",
            MEMORY_COMMAND_FILE,
        ]
        for path in files:
            with self.subTest(path=str(path)):
                self.assertTrue(path.is_file(), f"missing asset: {path}")
                self.assertGreater(len(path.read_text(encoding="utf-8").strip()), 0)


if __name__ == "__main__":
    unittest.main()
