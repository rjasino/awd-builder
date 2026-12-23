"""Unit and parity tests for the shared Component model and loader."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from awd_builder.core.errors import WorkflowError
from awd_builder.evals.components import load_canonical_components as load_eval_components
from awd_builder.sync.components import Component, load_canonical_components
from tests.sync.parity import populate_parity_project, snapshot_all_harnesses


class SharedComponentLoaderTests(unittest.TestCase):
    def test_loads_agents_skills_and_commands_as_typed_components(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            populate_parity_project(target)

            items = load_canonical_components(target)
            self.assertEqual(len(items), 3)
            self.assertTrue(all(isinstance(item, Component) for item in items))
            by_route = {item.route: item for item in items}
            self.assertEqual(set(by_route), {"agent/planner", "skill/my-skill", "command/review"})
            self.assertEqual(by_route["agent/planner"].kind, "agent")
            self.assertEqual(by_route["agent/planner"].name, "planner")
            self.assertEqual(by_route["agent/planner"].routes, ("agent/planner",))
            self.assertEqual(by_route["agent/planner"].frontmatter["description"], "Plans work clearly")

    def test_malformed_frontmatter_raises_workflow_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            agents = target / ".awd-builder/canonical/agents"
            agents.mkdir(parents=True)
            (agents / "broken.md").write_text("---\n: [unterminated\n---\n\nBody\n", encoding="utf-8")

            with self.assertRaises(WorkflowError):
                load_canonical_components(target)

    def test_duplicate_canonical_routes_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            agents = target / ".awd-builder/canonical/agents"
            agents.mkdir(parents=True)
            (agents / "first.md").write_text("---\nname: same\ndescription: A\n---\n\nA\n", encoding="utf-8")
            (agents / "second.md").write_text("---\nname: same\ndescription: B\n---\n\nB\n", encoding="utf-8")

            with self.assertRaisesRegex(WorkflowError, "duplicate canonical route 'agent/same'"):
                load_canonical_components(target)

    def test_evals_and_sync_receive_equal_components(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            populate_parity_project(target)

            sync_items = load_canonical_components(target)
            eval_items = load_eval_components(target)
            self.assertEqual(
                [(item.kind, item.name, item.source) for item in sync_items],
                [(item["kind"], item["name"], item["path"]) for item in eval_items],
            )

    def test_parity_snapshot_runs_cleanly(self) -> None:
        snapshots = snapshot_all_harnesses()
        self.assertGreater(len(snapshots), 0)
        for harness, files in snapshots.items():
            self.assertGreater(len(files), 0, f"no files for {harness}")


if __name__ == "__main__":
    unittest.main()
