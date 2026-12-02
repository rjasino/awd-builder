"""Harness-specific agent metadata override loading and validation."""

import re

import yaml

from ..core.constants import ANTIGRAVITY_AGENT_MODELS
from ..core.errors import WorkflowError
from .markdown import component_name, markdown_parts

HARNESS_HINTS = {
    "opencode": (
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
    "claude-code": (
        "# model: sonnet",
        "# tools:",
        "#   - Read",
        "# permissionMode: plan",
    ),
    "codex": (
        "# sandbox_mode: workspace-write",
        "# approval_policy: on-request",
        "# model_reasoning_effort: medium",
    ),
    "github-copilot": (
        "# tools:",
        '#   - "search/codebase"',
        "# user-invocable: true",
    ),
    "pi": (
        "# Pi agent exports use a skill fallback; add only metadata supported by that format.",
    ),
    "cursor": (
        "# model: sonnet-4",
        "# readonly: true",
    ),
    "antigravity": (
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
}

OPENCODE_AGENT_FIELDS = {
    "description",
    "mode",
    "permissions",
    "steps",
    "hidden",
    "color",
    "disabled",
    "request",
}
OPENCODE_DEPRECATED_AGENT_FIELDS = {
    "temperature",
    "top_p",
    "prompt",
    "permission",
    "tools",
    "disable",
    "maxSteps",
}
ANTIGRAVITY_AGENT_FIELDS = {
    "description",
    "tools",
    "mainAgent",
    "subagent",
    "model",
    "commandExecutionPolicy",
    "mcpServers",
    "skills",
    "plugins",
}
ANTIGRAVITY_EXECUTION_POLICIES = {"off", "auto", "eager", "sandbox"}


def validate_override_value(value, path, ancestors=None):
    """Ensure override YAML values are non-recursive scalars, lists, or string-keyed dicts."""
    if value is None or isinstance(value, (str, bool, int, float)):
        return
    if isinstance(value, list):
        ancestors = ancestors or set()
        if id(value) in ancestors:
            raise WorkflowError(f"agent override {path} cannot contain recursive YAML values")
        ancestors.add(id(value))
        for item in value:
            validate_override_value(item, path, ancestors)
        ancestors.remove(id(value))
        return
    if isinstance(value, dict):
        ancestors = ancestors or set()
        if id(value) in ancestors:
            raise WorkflowError(f"agent override {path} cannot contain recursive YAML values")
        ancestors.add(id(value))
        for key, item in value.items():
            if not isinstance(key, str):
                raise WorkflowError(f"agent override {path} mapping keys must be strings")
            validate_override_value(item, path, ancestors)
        ancestors.remove(id(value))
        return
    raise WorkflowError(
        f"agent override {path} values must be YAML scalars, lists, or mappings"
    )


def validate_antigravity_overrides(overrides, path):
    """Validate Antigravity-specific agent override fields."""
    unsupported = sorted(set(overrides) - ANTIGRAVITY_AGENT_FIELDS)
    if unsupported:
        raise WorkflowError(
            f"agent override {path} has unsupported Antigravity fields: "
            f"{', '.join(unsupported)}"
        )
    model = overrides.get("model")
    if model is not None and model not in ANTIGRAVITY_AGENT_MODELS:
        raise WorkflowError(
            f"agent override {path} 'model' must be one of: "
            f"{', '.join(ANTIGRAVITY_AGENT_MODELS)}"
        )
    policy = overrides.get("commandExecutionPolicy")
    if policy is not None and policy not in ANTIGRAVITY_EXECUTION_POLICIES:
        raise WorkflowError(
            f"agent override {path} 'commandExecutionPolicy' must be one of: "
            f"{', '.join(sorted(ANTIGRAVITY_EXECUTION_POLICIES))}"
        )
    for flag in ("mainAgent", "subagent"):
        value = overrides.get(flag)
        if value is not None and not isinstance(value, bool):
            raise WorkflowError(f"agent override {path} '{flag}' must be a boolean")
    for list_field in ("tools", "skills", "plugins"):
        value = overrides.get(list_field)
        if value is not None and (
            not isinstance(value, list) or not all(isinstance(item, str) for item in value)
        ):
            raise WorkflowError(
                f"agent override {path} '{list_field}' must be a list of strings"
            )
    mcp_servers = overrides.get("mcpServers")
    if mcp_servers is not None and (
        not isinstance(mcp_servers, list) or not all(isinstance(item, dict) for item in mcp_servers)
    ):
        raise WorkflowError(
            f"agent override {path} 'mcpServers' must be a list of mappings"
        )


def agent_overrides(target, harness, source):
    """Load and validate harness-specific overrides for a canonical agent."""
    metadata, _ = markdown_parts(source)
    name = component_name(metadata, source)
    path = target / ".awd-builder" / "overrides" / harness / "agents" / f"{name}.yaml"
    if not path.exists():
        return {}
    try:
        overrides = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, UnicodeError, yaml.YAMLError) as error:
        raise WorkflowError(f"could not read agent override {path}: {error}") from error
    if not isinstance(overrides, dict):
        raise WorkflowError(f"agent override {path} must be a YAML mapping")
    if any(
        not isinstance(key, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]*", key)
        for key in overrides
    ):
        raise WorkflowError(f"agent override {path} keys must be simple frontmatter field names")
    for value in overrides.values():
        validate_override_value(value, path)
    if "name" in overrides:
        raise WorkflowError(
            f"agent override {path} cannot set 'name'; the canonical agent name determines the output identity"
        )
    if harness == "opencode":
        deprecated = sorted(set(overrides) & OPENCODE_DEPRECATED_AGENT_FIELDS)
        if deprecated:
            raise WorkflowError(
                f"agent override {path} uses deprecated OpenCode V1 fields: "
                f"{', '.join(deprecated)}; use V2 fields such as 'permissions' instead"
            )
        if "model" in overrides:
            raise WorkflowError(
                f"agent override {path} cannot set 'model'; set 'model' on the agent "
                "in workflow-plan.yaml instead"
            )
        unsupported = sorted(set(overrides) - OPENCODE_AGENT_FIELDS)
        if unsupported:
            raise WorkflowError(
                f"agent override {path} has unsupported OpenCode V2 fields: "
                f"{', '.join(unsupported)}"
            )
    if harness == "codex" and "developer_instructions" in overrides:
        raise WorkflowError(
            f"agent override {path} cannot set 'developer_instructions'; "
            "instructions come from the canonical agent body"
        )
    if harness == "antigravity":
        validate_antigravity_overrides(overrides, path)
    return overrides


def merge_metadata(metadata, overrides):
    """Merge override fields onto canonical metadata, dropping keys set to None."""
    merged = dict(metadata)
    for key, value in overrides.items():
        if value is None:
            merged.pop(key, None)
        else:
            merged[key] = value
    return merged


def find_canonical_agent(target, requested_name):
    """Locate a canonical agent by name or stem and return its canonical name."""
    from ..core.constants import CANONICAL_AGENTS

    agents_dir = target / CANONICAL_AGENTS
    if not agents_dir.is_dir():
        raise WorkflowError(f"canonical agent directory not found: {agents_dir}")

    matches = []
    try:
        sources = sorted(agents_dir.glob("*.md"))
        for source in sources:
            metadata, _ = markdown_parts(source)
            name = component_name(metadata, source)
            if requested_name in (name, source.stem):
                matches.append(name)
    except (OSError, UnicodeError) as error:
        raise WorkflowError(f"could not read canonical agents in {agents_dir}: {error}") from error

    if not matches:
        available = sorted({component_name(markdown_parts(source)[0], source) for source in sources})
        names = ", ".join(available) or "none"
        raise WorkflowError(f"agent '{requested_name}' not found in {agents_dir}; available agents: {names}")
    if len(matches) > 1:
        raise WorkflowError(f"agent name '{requested_name}' is ambiguous in {agents_dir}")
    return matches[0]


def init_agent_override(target, harness, agent_name):
    """Create a starter harness-specific agent metadata override file."""
    from .engine import ensure_canonical_layout

    ensure_canonical_layout(target)
    name = find_canonical_agent(target, agent_name)
    destination = target / ".awd-builder" / "overrides" / harness / "agents" / f"{name}.yaml"
    if destination.exists():
        raise WorkflowError(f"{destination} already exists; it was left unchanged")
    destination.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        f"# Harness-specific metadata for the '{name}' agent ({harness}).",
        "# Uncomment and edit the fields you need, then run awd-builder sync.",
        "# Override values take precedence over generated metadata; null removes a generated field.",
    ]
    lines.extend(HARNESS_HINTS[harness])
    destination.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return destination
