"""Shared sync parity fixture helper for verifying byte-identical harness outputs."""

from __future__ import annotations

import tempfile
from pathlib import Path

from awd_builder.core.constants import WORKFLOW_HARNESS_NAMES
from awd_builder.sync import build_outputs

SAMPLE_AGENT = "---\ndescription: Plans work clearly\n---\n\n# Planner\n\nPlan carefully.\n"
SAMPLE_COMMAND = "---\ndescription: Reviews code changes\n---\n\nReview the diff.\n"
SAMPLE_SKILL = "---\nname: my-skill\ndescription: Helpful skill\n---\n\n# My Skill\n\nUse this skill.\n"


def populate_parity_project(target: Path) -> None:
    """Populate target with canonical agent, command, and skill fixtures."""
    (target / ".awd-builder/canonical/agents").mkdir(parents=True, exist_ok=True)
    (target / ".awd-builder/canonical/commands").mkdir(parents=True, exist_ok=True)
    (target / ".awd-builder/canonical/skills/my-skill").mkdir(parents=True, exist_ok=True)
    (target / ".awd-builder/canonical/agents/planner.md").write_text(
        SAMPLE_AGENT, encoding="utf-8"
    )
    (target / ".awd-builder/canonical/commands/review.md").write_text(
        SAMPLE_COMMAND, encoding="utf-8"
    )
    (target / ".awd-builder/canonical/skills/my-skill/SKILL.md").write_text(
        SAMPLE_SKILL, encoding="utf-8"
    )


def snapshot_all_harnesses(
    harnesses: tuple[str, ...] = WORKFLOW_HARNESS_NAMES,
) -> dict[str, dict[str, bytes]]:
    """Run sync output generation for each harness on a fresh fixture and return normalized bytes."""
    snapshots: dict[str, dict[str, bytes]] = {}
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp)
        populate_parity_project(target)
        for harness in harnesses:
            outputs, _ = build_outputs(target, [harness], active_agents_harness=harness)
            snapshots[harness] = {
                rel.as_posix(): data.replace(b"\r\n", b"\n")
                for rel, data in sorted(outputs.items(), key=lambda item: item[0].as_posix())
            }
    return snapshots
