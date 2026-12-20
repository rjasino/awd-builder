"""Characterization tests for workflow-plan and app-plan loading across sync and switch."""

from __future__ import annotations

import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from awd_builder.cli.main import main

WORKFLOW_PLAN = """\
version: 1
name: sample-flow
description: Sample workflow
generator: claude-code
harnesses:
  - opencode
  - claude-code
agents:
  - name: planner
    description: Plans work
"""

LEGACY_WORKFLOW_PLAN = """\
version: 1
name: legacy-flow
description: Legacy workflow using tool and model
tool: claude-code
model: sonnet
agents:
  - name: planner
    description: Plans work
"""

APP_PLAN = """\
version: 1
name: sample-app
description: Sample app
integration: opencode
"""


def _write_canonical(project: Path) -> None:
    agents = project / ".awd-builder/canonical/agents"
    agents.mkdir(parents=True, exist_ok=True)
    (agents / "planner.md").write_text(
        "---\ndescription: Plans work\n---\n\nPlan carefully.\n",
        encoding="utf-8",
    )


class PlanKindCharacterizationTests(unittest.TestCase):
    def test_sync_and_switch_with_workflow_plan(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            _write_canonical(project)
            (project / "workflow-plan.yaml").write_text(WORKFLOW_PLAN, encoding="utf-8")

            out = io.StringIO()
            with redirect_stdout(out):
                code = main(["sync", str(project), "--dry-run"])
            self.assertEqual(code, 0)
            self.assertIn("opencode", out.getvalue())

            out = io.StringIO()
            with redirect_stdout(out):
                code = main(["switch", "opencode", str(project), "--dry-run"])
            self.assertEqual(code, 0)
            self.assertIn("Would switch active harness to opencode", out.getvalue())

    def test_sync_with_legacy_tool_and_model_plan(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            _write_canonical(project)
            (project / "workflow-plan.yaml").write_text(LEGACY_WORKFLOW_PLAN, encoding="utf-8")

            out = io.StringIO()
            with redirect_stdout(out):
                code = main(["sync", str(project), "--dry-run"])
            self.assertEqual(code, 0)
            self.assertIn("claude-code", out.getvalue())

    def test_sync_and_switch_with_app_plan(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            _write_canonical(project)
            (project / "app-workflow-plan.yaml").write_text(APP_PLAN, encoding="utf-8")

            out = io.StringIO()
            with redirect_stdout(out):
                code = main(["sync", str(project), "--plan", "app-workflow-plan.yaml", "--dry-run"])
            self.assertEqual(code, 0)
            self.assertIn("opencode", out.getvalue())

            out = io.StringIO()
            with redirect_stdout(out):
                code = main(
                    ["switch", "opencode", str(project), "--plan", "app-workflow-plan.yaml", "--dry-run"]
                )
            self.assertEqual(code, 0)
            self.assertIn("Would switch active harness to opencode", out.getvalue())


if __name__ == "__main__":
    unittest.main()
