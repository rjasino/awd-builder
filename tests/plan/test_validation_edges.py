import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from awd_builder.core.errors import WorkflowError  # noqa: E402
from awd_builder.plan.validation import validate_plan  # noqa: E402


def _base_plan(**overrides):
    plan = {
        "name": "sample",
        "generator": "claude-code",
        "harnesses": ["claude-code"],
    }
    plan.update(overrides)
    return plan


class ValidationEdgeTests(unittest.TestCase):
    def test_validate_plan_accepts_relative_folders(self):
        validate_plan(_base_plan(folders=["workflows/intake", "notes"]))

    def test_validate_plan_rejects_absolute_folder_path(self):
        abs_folder = str(Path(tempfile.gettempdir()).resolve())
        with self.assertRaisesRegex(WorkflowError, "relative path inside the project"):
            validate_plan(_base_plan(folders=[abs_folder]))

    def test_validate_plan_rejects_parent_traversal_in_folders(self):
        for bad in ("../outside", "a/../b", ".."):
            with self.subTest(folder=bad):
                with self.assertRaisesRegex(WorkflowError, "relative path inside the project"):
                    validate_plan(_base_plan(folders=[bad]))

    def test_validate_plan_rejects_invalid_folders_shape(self):
        for bad in ("docs", [""], [123]):
            with self.subTest(folders=bad):
                with self.assertRaisesRegex(WorkflowError, "'folders' must be a list of paths"):
                    validate_plan(_base_plan(folders=bad))

    def test_validate_plan_rejects_duplicate_names_across_kinds(self):
        entry = {"name": "review-item", "description": "Review an item."}
        for first, second in (
            ("agents", "skills"),
            ("agents", "commands"),
            ("skills", "commands"),
        ):
            with self.subTest(first=first, second=second):
                plan = _base_plan(**{first: [entry], second: [entry]})
                with self.assertRaisesRegex(
                    WorkflowError, f"name 'review-item' is used more than once \\({first} and {second}\\)"
                ):
                    validate_plan(plan)


if __name__ == "__main__":
    unittest.main()
