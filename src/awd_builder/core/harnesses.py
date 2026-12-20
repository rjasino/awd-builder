"""Harness descriptors, registry, name normalization, and active harness resolution."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping


@dataclass(frozen=True)
class HarnessSpec:
    """Single-source metadata for a supported coding harness."""

    name: str
    aliases: tuple[str, ...]
    uses_agents_dir: bool
    skills_dir: str
    speckit_key: str | None
    hints: tuple[str, ...]
    capabilities: Mapping[str, str]


HARNESS_SPECS: dict[str, HarnessSpec] = {
    "opencode": HarnessSpec(
        name="opencode",
        aliases=(),
        uses_agents_dir=True,
        skills_dir=".agents/skills",
        speckit_key="opencode",
        hints=(
            "# mode: primary",
            "# permissions:",
            "#   - action: edit",
            '#     resource: "*"',
            "#     effect: deny",
            "# steps: 8",
            "# hidden: true",
            '# color: "#ff6b6b"',
            "# Set model on the agent in workflow-plan.yaml, not in this override.",
        ),
        capabilities={
            "agents": "native",
            "skills": "native",
            "commands": "native",
            "script_gates": "native",
            "approval_gates": "native",
            "multimodal_sop": "native",
            "notes": "Supports native subagents, skills, commands, and gate definitions.",
        },
    ),
    "claude-code": HarnessSpec(
        name="claude-code",
        aliases=(),
        uses_agents_dir=False,
        skills_dir=".claude/skills",
        speckit_key="claude",
        hints=(
            "# model: sonnet",
            "# tools:",
            "#   - Read",
            "# permissionMode: plan",
        ),
        capabilities={
            "agents": "native",
            "skills": "native",
            "commands": "native",
            "script_gates": "native",
            "approval_gates": "native",
            "multimodal_sop": "native",
            "notes": "Supports native agents, skills, commands, and gate definitions.",
        },
    ),
    "codex": HarnessSpec(
        name="codex",
        aliases=(),
        uses_agents_dir=True,
        skills_dir=".agents/skills",
        speckit_key="codex",
        hints=(
            "# sandbox_mode: workspace-write",
            "# approval_policy: on-request",
            "# model_reasoning_effort: medium",
        ),
        capabilities={
            "agents": "native",
            "skills": "native",
            "commands": "native",
            "script_gates": "instruction",
            "approval_gates": "instruction",
            "multimodal_sop": "native",
            "notes": "Gates rely on prompt-level enforcement.",
        },
    ),
    "github-copilot": HarnessSpec(
        name="github-copilot",
        aliases=(),
        uses_agents_dir=True,
        skills_dir=".agents/skills",
        speckit_key="copilot",
        hints=(
            "# tools:",
            '#   - "search/codebase"',
            "# user-invocable: true",
        ),
        capabilities={
            "agents": "native",
            "skills": "native",
            "commands": "native",
            "script_gates": "instruction",
            "approval_gates": "instruction",
            "multimodal_sop": "unsupported",
            "notes": "Gates rely on prompt-level enforcement.",
        },
    ),
    "pi": HarnessSpec(
        name="pi",
        aliases=(),
        uses_agents_dir=True,
        skills_dir=".agents/skills",
        speckit_key="pi",
        hints=(
            "# Pi agent exports use a skill fallback; add only metadata supported by that format.",
        ),
        capabilities={
            "agents": "partial",
            "skills": "native",
            "commands": "native",
            "script_gates": "instruction",
            "approval_gates": "instruction",
            "multimodal_sop": "unsupported",
            "notes": "Agents project as skills; gates rely on prompt-level enforcement.",
        },
    ),
    "cursor": HarnessSpec(
        name="cursor",
        aliases=(),
        uses_agents_dir=False,
        skills_dir=".cursor/skills",
        speckit_key="cursor-agent",
        hints=(
            "# model: sonnet-4",
            "# readonly: true",
        ),
        capabilities={
            "agents": "native",
            "skills": "native",
            "commands": "native",
            "script_gates": "instruction",
            "approval_gates": "instruction",
            "multimodal_sop": "unsupported",
            "notes": "Gates rely on prompt-level enforcement.",
        },
    ),
    "antigravity": HarnessSpec(
        name="antigravity",
        aliases=("agy",),
        uses_agents_dir=True,
        skills_dir=".agents/skills",
        speckit_key=None,
        hints=(
            "# mainAgent: true",
            "# subagent: true",
            "# commandExecutionPolicy: sandbox  # off | auto | eager | sandbox",
            "# tools:",
            "#   - view_file",
            "#   - grep_search",
            "#   - run_command",
            "# skills:",
            "#   - skills/my-helper-skill",
            "# plugins: []",
            "# mcpServers: []",
            "# Set model on the agent in workflow-plan.yaml (inherit, flash, or pro), or override here.",
        ),
        capabilities={
            "agents": "native",
            "skills": "native",
            "commands": "native",
            "script_gates": "partial",
            "approval_gates": "partial",
            "multimodal_sop": "native",
            "notes": "Command routes rely on prompt-level gate enforcement.",
        },
    ),
}

_HARNESS_ALIASES: dict[str, str] = {
    alias: spec.name
    for spec in HARNESS_SPECS.values()
    for alias in spec.aliases
}
_AGENTS_DIR_SET: frozenset[str] = frozenset(
    name for name, spec in HARNESS_SPECS.items() if spec.uses_agents_dir
)


def get_harness_spec(name: str) -> HarnessSpec:
    """Return the HarnessSpec for a canonical harness name or alias."""
    canonical = normalize_harness_name(name)
    return HARNESS_SPECS[canonical]


def normalize_harness_name(name: Any) -> Any:
    """Map CLI aliases (such as 'agy') to canonical harness names."""
    if not isinstance(name, str):
        return name
    cleaned = name.strip()
    return _HARNESS_ALIASES.get(cleaned, cleaned)


def resolve_active_harness(target: Any, harnesses: list[str] | tuple[str, ...], plan: dict[str, Any] | None = None) -> str | None:
    """Determine the active harness from local state, plan default, or harness list."""
    from .state import load_state

    state = load_state(target)
    active = state.get("active_harness")
    if isinstance(active, str):
        normalized = normalize_harness_name(active)
        if normalized in harnesses:
            return normalized
    if plan and plan.get("default_harness") is not None:
        normalized_default = normalize_harness_name(plan["default_harness"])
        if normalized_default in harnesses:
            return normalized_default
    return harnesses[0] if harnesses else None


def resolve_active_agents_harness(target: Any, harnesses: list[str] | tuple[str, ...], plan: dict[str, Any] | None = None) -> str | None:
    """Return the active harness responsible for shared `.agents/` outputs, if any."""
    active = resolve_active_harness(target, harnesses, plan)
    if active in _AGENTS_DIR_SET:
        return active
    for harness in harnesses:
        if harness in _AGENTS_DIR_SET:
            return harness
    return None
