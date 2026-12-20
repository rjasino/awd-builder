"""Unit tests verifying HarnessSpec registry and derived harness tables."""

from __future__ import annotations

import unittest

from awd_builder.core.constants import (
    AGENTS_DIR_HARNESSES,
    HARNESS_ALIASES,
    HARNESS_CAPABILITIES,
    HARNESS_NAMES,
    WORKFLOW_HARNESS_NAMES,
)
from awd_builder.core.harnesses import HARNESS_SPECS, HarnessSpec, get_harness_spec
from awd_builder.sync.outputs import SPEC_KIT_INTEGRATIONS
from awd_builder.sync.overrides import HARNESS_HINTS
from tests.sync.parity import snapshot_all_harnesses


class HarnessRegistryTests(unittest.TestCase):
    def test_derived_tables_match_pre_refactor_values(self) -> None:
        self.assertEqual(
            HARNESS_NAMES,
            ("opencode", "claude-code", "codex", "github-copilot", "pi", "cursor"),
        )
        self.assertEqual(
            WORKFLOW_HARNESS_NAMES,
            ("opencode", "claude-code", "codex", "github-copilot", "pi", "cursor", "antigravity"),
        )
        self.assertEqual(HARNESS_ALIASES, {"agy": "antigravity"})
        self.assertEqual(
            set(AGENTS_DIR_HARNESSES),
            {"antigravity", "opencode", "codex", "github-copilot", "pi"},
        )
        self.assertEqual(
            SPEC_KIT_INTEGRATIONS,
            {
                "opencode": "opencode",
                "claude-code": "claude",
                "codex": "codex",
                "github-copilot": "copilot",
                "pi": "pi",
                "cursor": "cursor-agent",
            },
        )
        self.assertEqual(set(HARNESS_HINTS.keys()), set(WORKFLOW_HARNESS_NAMES))
        self.assertEqual(set(HARNESS_CAPABILITIES.keys()), set(WORKFLOW_HARNESS_NAMES))

    def test_every_harness_has_a_spec_and_unique_aliases(self) -> None:
        seen_aliases: set[str] = set()
        for name in WORKFLOW_HARNESS_NAMES:
            spec = get_harness_spec(name)
            self.assertIsInstance(spec, HarnessSpec)
            self.assertEqual(spec.name, name)
            self.assertTrue(spec.skills_dir)
            self.assertTrue(spec.hints)
            for alias in spec.aliases:
                self.assertNotIn(alias, seen_aliases, f"duplicate alias {alias}")
                self.assertNotIn(alias, HARNESS_SPECS, f"alias {alias} collides with harness name")
                seen_aliases.add(alias)

    def test_all_harnesses_produce_parity_outputs(self) -> None:
        snapshots = snapshot_all_harnesses()
        self.assertEqual(set(snapshots.keys()), set(WORKFLOW_HARNESS_NAMES))


if __name__ == "__main__":
    unittest.main()
