"""Verify bundled non-Python assets exist and load."""

import re
import unittest
from pathlib import Path

from awd_builder.core.constants import (
    APP_PLAN_TEMPLATE,
    CUSTOM_BUILDER_SKILLS,
    ENHANCE_COMMAND_FILE,
    ENHANCE_SKILL_DIR,
    MEMORY_COMMAND_FILE,
    MEMORY_SKILL_DIR,
    ONBOARDING_COMMAND_FILE,
    ONBOARDING_SKILL_DIR,
    PLAN_PRESETS,
    PLAN_TEMPLATE,
    RESOURCES_DIR,
    TRACE_SKILL_DIR,
)
from awd_builder.plan.loader import load_plan


class PackageDataTests(unittest.TestCase):
    def test_bundled_assets_exist_and_are_nonempty(self):
        files = [
            PLAN_TEMPLATE,
            APP_PLAN_TEMPLATE,
            *(RESOURCES_DIR / "skills" / name / "SKILL.md" for name in CUSTOM_BUILDER_SKILLS),
            MEMORY_SKILL_DIR / "SKILL.md",
            ONBOARDING_SKILL_DIR / "SKILL.md",
            TRACE_SKILL_DIR / "SKILL.md",
            ENHANCE_SKILL_DIR / "SKILL.md",
            MEMORY_COMMAND_FILE,
            ONBOARDING_COMMAND_FILE,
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
                self.assertIn("external_skills", plan)
                self.assertGreater(len(plan["external_skills"]), 0)
                for entry in plan["external_skills"]:
                    self.assertIn("repo", entry)
                    self.assertIn("skill", entry)

    def test_pyproject_package_data_includes_all_bundled_skills(self):
        repo_root = Path(__file__).resolve().parent.parent
        pyproject_text = (repo_root / "pyproject.toml").read_text(encoding="utf-8")
        skills_root = repo_root / "src" / "awd_builder" / "resources" / "skills"
        for skill_dir in sorted(p for p in skills_root.iterdir() if p.is_dir()):
            expected = f'"resources/skills/{skill_dir.name}/*.md"'
            with self.subTest(skill=skill_dir.name):
                self.assertIn(expected, pyproject_text)

    def test_bundled_resources_do_not_use_legacy_canonical_sources(self):
        resources = Path(__file__).resolve().parent.parent / "src" / "awd_builder" / "resources"
        legacy = re.compile(r"\.agents/(?:agents|commands)\b")
        for path in sorted(resources.rglob("*")):
            if not path.is_file() or path.suffix not in {".md", ".yaml", ".yml", ".txt"}:
                continue
            text = path.read_text(encoding="utf-8")
            for number, line in enumerate(text.splitlines(), 1):
                if legacy.search(line) and "legacy" not in line.lower():
                    self.fail(f"{path.name}:{number} references legacy canonical source: {line.strip()}")


if __name__ == "__main__":
    unittest.main()
