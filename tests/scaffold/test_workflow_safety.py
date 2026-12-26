import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from awd_builder.core.errors import WorkflowError  # noqa: E402
from awd_builder.scaffold.workflow import scaffold  # noqa: E402


def _symlinks_supported():
    """Return True when the current process may create symlinks (not true on unprivileged Windows)."""
    with tempfile.TemporaryDirectory() as tmp:
        try:
            (Path(tmp) / "link").symlink_to(Path(tmp))
        except (OSError, NotImplementedError):
            return False
    return True


SYMLINKS_SUPPORTED = _symlinks_supported()


def _minimal_plan(*, with_script=False):
    plan = {
        "name": "safety-test",
        "generator": "claude-code",
        "harnesses": ["claude-code"],
        "external_skills": [],
        "agents": [
            {
                "name": "planner",
                "description": "Plans work.",
                "instructions": "Write a concise plan.",
            }
        ],
        "skills": [],
        "commands": [],
    }
    if with_script:
        plan["scripts"] = [
            {
                "name": "check",
                "runtime": "python",
                "description": "Run check.",
            }
        ]
    return plan


class ScaffoldSnapshotGuardTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.target = Path(self.temp.name)
        (self.target / "existing.txt").write_text("original", encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def test_scaffold_succeeds_when_only_expected_component_file_is_written(self):
        def fake_agent(_tool, _prompt, cwd, **_kwargs):
            out = cwd / ".awd-builder" / "canonical" / "agents" / "planner.md"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text("# planner\n", encoding="utf-8")
            return 0, "", ""

        with patch("awd_builder.scaffold.workflow.run_agent", side_effect=fake_agent), redirect_stdout(StringIO()):
            scaffold(_minimal_plan(), self.target, dry_run=False)

        self.assertTrue((self.target / ".awd-builder/canonical/agents/planner.md").is_file())
        self.assertEqual((self.target / "existing.txt").read_text(encoding="utf-8"), "original")

    def test_scaffold_fails_when_generator_creates_unexpected_file(self):
        def stray_agent(_tool, _prompt, cwd, **_kwargs):
            out = cwd / ".awd-builder" / "canonical" / "agents" / "planner.md"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text("# planner\n", encoding="utf-8")
            (cwd / "stray.txt").write_text("oops", encoding="utf-8")
            return 0, "", ""

        with patch("awd_builder.scaffold.workflow.run_agent", side_effect=stray_agent), redirect_stdout(StringIO()):
            with self.assertRaisesRegex(WorkflowError, r"stray\.txt"):
                scaffold(_minimal_plan(), self.target, dry_run=False)

    @unittest.skipUnless(SYMLINKS_SUPPORTED, "symlinks unavailable")
    def test_scaffold_fails_when_generator_creates_unexpected_symlink(self):
        def symlink_agent(_tool, _prompt, cwd, **_kwargs):
            out = cwd / ".awd-builder" / "canonical" / "agents" / "planner.md"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text("# planner\n", encoding="utf-8")
            (cwd / "stray-link").symlink_to(cwd / "existing.txt")
            return 0, "", ""

        with patch("awd_builder.scaffold.workflow.run_agent", side_effect=symlink_agent), redirect_stdout(StringIO()):
            with self.assertRaisesRegex(WorkflowError, r"stray-link"):
                scaffold(_minimal_plan(), self.target, dry_run=False)

    @unittest.skipUnless(SYMLINKS_SUPPORTED, "symlinks unavailable")
    def test_scaffold_fails_when_generator_writes_expected_file_as_symlink(self):
        with tempfile.TemporaryDirectory() as external_tmp:
            external_file = Path(external_tmp) / "outside.md"
            external_file.write_text("# outside\n", encoding="utf-8")

            def symlink_agent(_tool, _prompt, cwd, **_kwargs):
                out = cwd / ".awd-builder" / "canonical" / "agents" / "planner.md"
                out.parent.mkdir(parents=True, exist_ok=True)
                out.symlink_to(external_file)
                return 0, "", ""

            with patch("awd_builder.scaffold.workflow.run_agent", side_effect=symlink_agent), redirect_stdout(StringIO()):
                with self.assertRaisesRegex(WorkflowError, r"contains a symlink"):
                    scaffold(_minimal_plan(), self.target, dry_run=False)

    def test_scaffold_fails_when_generator_modifies_existing_file(self):
        def mutating_agent(_tool, _prompt, cwd, **_kwargs):
            out = cwd / ".awd-builder" / "canonical" / "agents" / "planner.md"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text("# planner\n", encoding="utf-8")
            (cwd / "existing.txt").write_text("tampered", encoding="utf-8")
            return 0, "", ""

        with patch("awd_builder.scaffold.workflow.run_agent", side_effect=mutating_agent), redirect_stdout(StringIO()):
            with self.assertRaisesRegex(WorkflowError, r"existing\.txt"):
                scaffold(_minimal_plan(), self.target, dry_run=False)

    def test_scaffold_fails_when_generator_deletes_existing_file(self):
        def deleting_agent(_tool, _prompt, cwd, **_kwargs):
            out = cwd / ".awd-builder" / "canonical" / "agents" / "planner.md"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text("# planner\n", encoding="utf-8")
            (cwd / "existing.txt").unlink()
            return 0, "", ""

        with patch("awd_builder.scaffold.workflow.run_agent", side_effect=deleting_agent), redirect_stdout(StringIO()):
            with self.assertRaisesRegex(WorkflowError, r"existing\.txt"):
                scaffold(_minimal_plan(), self.target, dry_run=False)

    def test_scaffold_fails_when_script_generator_touches_unexpected_file(self):
        def fake_agent(_tool, _prompt, cwd, **_kwargs):
            agent_out = cwd / ".awd-builder" / "canonical" / "agents" / "planner.md"
            if not agent_out.exists():
                agent_out.parent.mkdir(parents=True, exist_ok=True)
                agent_out.write_text("# planner\n", encoding="utf-8")
                return 0, "", ""
            (cwd / "unexpected_from_script.txt").write_text("oops", encoding="utf-8")
            return 0, "", ""

        with patch("awd_builder.scaffold.workflow.run_agent", side_effect=fake_agent), redirect_stdout(StringIO()):
            with self.assertRaisesRegex(WorkflowError, r"unexpected_from_script\.txt"):
                scaffold(_minimal_plan(with_script=True), self.target, dry_run=False)


if __name__ == "__main__":
    unittest.main()
