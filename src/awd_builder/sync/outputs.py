"""Render canonical agents, commands, and skills into harness-specific outputs."""

from pathlib import Path

from ..core.constants import (
    AGENTS_DIR_HARNESSES,
    CANONICAL_SKILLS,
    LEGACY_CANONICAL_SKILLS,
)
from ..core.errors import WorkflowError
from ..core.harnesses import HARNESS_SPECS, resolve_active_agents_harness
from ..plan.exclusions import is_route_excluded
from ..plan.validation import check_opencode_model
from .components import load_canonical_components
from .gates import (
    append_gate_instructions,
    gate_enforcement_warnings,
    load_canonical_gates,
    load_canonical_scripts,
    load_onboarding_gate,
    matching_gates,
)
from .markdown import (
    component_description,
    component_name,
    component_routes,
    markdown_parts,
    toml_key,
    toml_value,
    yaml_frontmatter,
)
from .overrides import agent_overrides, merge_metadata

INTERNAL_FALLBACK_SKILL_PREFIXES = ("awd-agent-", "awd-command-")
SPEC_KIT_INTEGRATIONS = {name: spec.speckit_key for name, spec in HARNESS_SPECS.items() if spec.speckit_key is not None}


def _agent_claude_code(source, metadata, name, description, model, body, overrides):
    fields = {"name": name, "description": description}
    if model:
        fields["model"] = model
    skills = metadata.get("skills") or []
    if isinstance(skills, str):
        skills = [skills]
    if not isinstance(skills, list) or not all(isinstance(skill, str) for skill in skills):
        raise WorkflowError(f"'skills' in {source} must be a list of skill names")
    if "workflow-memory" in body and "workflow-memory" not in skills:
        skills.append("workflow-memory")
    if skills:
        fields["skills"] = skills
    return Path(".claude/agents") / f"{name}.md", yaml_frontmatter(merge_metadata(fields, overrides), body)


def _agent_opencode(source, metadata, name, description, model, body, overrides):
    fields = {"description": description, "mode": "subagent"}
    if model:
        check_opencode_model(model, f"'model' in {source}")
        fields["model"] = model
    return Path(".opencode/agents") / f"{name}.md", yaml_frontmatter(merge_metadata(fields, overrides), body)


def _agent_codex(source, metadata, name, description, model, body, overrides):
    fields = {
        "name": name,
        "description": description,
        "developer_instructions": body,
    }
    if model:
        fields["model"] = model
    fields = merge_metadata(fields, overrides)
    lines = [f"{toml_key(key)} = {toml_value(value)}" for key, value in fields.items()]
    return Path(".codex/agents") / f"{name}.toml", "\n".join(lines) + "\n"


def _agent_markdown_writer(directory, suffix=".md"):
    def _writer(source, metadata, name, description, model, body, overrides):
        fields = {"name": name, "description": description}
        if model:
            fields["model"] = model
        return Path(directory) / f"{name}{suffix}", yaml_frontmatter(merge_metadata(fields, overrides), body)

    return _writer


def _agent_fallback(source, metadata, name, description, model, body, overrides):
    return fallback_skill("agent", name, description, body, overrides)


_AGENT_WRITERS = {
    "claude-code": _agent_claude_code,
    "opencode": _agent_opencode,
    "codex": _agent_codex,
    "github-copilot": _agent_markdown_writer(".github/agents", ".agent.md"),
    "cursor": _agent_markdown_writer(".cursor/agents"),
    "antigravity": _agent_markdown_writer(".agents/agents"),
    "pi": _agent_fallback,
}


def _command_frontmatter_writer(directory, suffix=".md", *, include_name=False):
    def _writer(name, description, body):
        fields = {"name": name, "description": description} if include_name else {"description": description}
        return Path(directory) / f"{name}{suffix}", yaml_frontmatter(fields, body)

    return _writer


def _command_pi(name, description, body):
    return Path(".pi/prompts") / f"{name}.md", body.rstrip() + "\n"


def _command_fallback(name, description, body):
    return fallback_skill("command", name, description, body)


_COMMAND_WRITERS = {
    "claude-code": _command_frontmatter_writer(".claude/commands"),
    "cursor": _command_frontmatter_writer(".cursor/commands"),
    "opencode": _command_frontmatter_writer(".opencode/commands"),
    "github-copilot": _command_frontmatter_writer(".github/prompts", ".prompt.md", include_name=True),
    "pi": _command_pi,
    "codex": _command_fallback,
    "antigravity": _command_fallback,
}


def agent_output(harness, source, overrides=None, *, gates=(), scripts=None):
    """Render one canonical agent file for the target harness."""
    overrides = overrides or {}
    metadata, body = markdown_parts(source)
    name = component_name(metadata, source)
    description = component_description(metadata, source)
    model = metadata.get("model")
    body = append_gate_instructions(body, matching_gates(gates, f"agent/{name}"), scripts or {})
    writer = _AGENT_WRITERS.get(harness, _agent_fallback)
    return writer(source, metadata, name, description, model, body, overrides)


def command_output(harness, source, *, gates=(), scripts=None):
    """Render one canonical command file for the target harness."""
    metadata, body = markdown_parts(source)
    name = component_name(metadata, source)
    description = component_description(metadata, source)
    body = append_gate_instructions(body, matching_gates(gates, f"command/{name}"), scripts or {})
    writer = _COMMAND_WRITERS.get(harness, _command_fallback)
    return writer(name, description, body)


def fallback_skill(kind, name, description, body, overrides=None):
    """Render an agent or command as an `.agents/skills/awd-<kind>-<name>/SKILL.md` fallback."""
    skill_name = f"awd-{kind}-{name}"
    metadata = merge_metadata({"name": skill_name, "description": description}, overrides or {})
    skill = yaml_frontmatter(metadata, body)
    return Path(".agents/skills") / skill_name / "SKILL.md", skill


def is_component_excluded(kind, source, exclusions):
    """Return True when a canonical component file matches any exclusion pattern."""
    if not exclusions:
        return False
    return any(is_route_excluded(route, exclusions) for route in component_routes(kind, source))


def skill_outputs(harness, source_dir, *, exclusions=(), gates=(), scripts=None):
    """Collect skill output bytes for a harness from canonical skills directory."""
    spec = HARNESS_SPECS.get(harness)
    if spec is None:
        return {}
    destination_root = Path(spec.skills_dir)

    outputs = {}
    if not source_dir.is_dir():
        return outputs
    excluded_skill_dirs = set()
    if exclusions:
        for skill_file in source_dir.rglob("SKILL.md"):
            if is_route_excluded(f"skill/{skill_file.parent.name}", exclusions):
                excluded_skill_dirs.add(skill_file.parent.relative_to(source_dir))
    for source in source_dir.rglob("*"):
        if source.is_file():
            relative = source.relative_to(source_dir)
            if excluded_skill_dirs and any(
                parent in excluded_skill_dirs
                for parent in (relative.parent, *relative.parent.parents)
                if parent != Path(".")
            ):
                continue
            destination = destination_root / relative
            data = source.read_bytes()
            if source.name == "SKILL.md":
                metadata, body = markdown_parts(source)
                skill_name = str(metadata.get("name") or source.parent.name)
                matched = matching_gates(gates, f"skill/{skill_name}")
                if matched:
                    body = append_gate_instructions(body, matched, scripts or {})
                if "name" in metadata and "description" in metadata:
                    data = yaml_frontmatter(metadata, body).encode("utf-8")
                elif matched:
                    data = (yaml_frontmatter(metadata, body) if metadata else body.rstrip() + "\n").encode("utf-8")
            outputs[destination] = data
    return outputs


def build_outputs(target, harnesses, *, active_agents_harness=None, exclusions=()):
    """Build all harness output files and warnings from canonical components."""
    outputs = {}
    warnings = []
    skills_dir = target / CANONICAL_SKILLS
    gates = load_canonical_gates(target)
    onboarding_gate = load_onboarding_gate(target)
    if onboarding_gate is not None:
        gates = [onboarding_gate, *gates]
    scripts = load_canonical_scripts(target)
    fallback_skills = {}
    if active_agents_harness is None:
        active_agents_harness = resolve_active_agents_harness(target, harnesses)

    canonical_items = load_canonical_components(target, exclusions=exclusions, validate_skill_names=False)
    agents = [item for item in canonical_items if item.kind == "agent"]
    commands = [item for item in canonical_items if item.kind == "command"]
    skills = [item for item in canonical_items if item.kind == "skill"]

    for harness in harnesses:
        is_active_agents = harness == active_agents_harness
        if harness == "antigravity" and not is_active_agents:
            warnings.append(
                f"antigravity: skipped .agents/ outputs because '{active_agents_harness}' is the active "
                ".agents/ harness (run 'awd-builder switch antigravity' to activate)"
            )
        else:
            for item in agents:
                source = item.source
                overrides = agent_overrides(target, harness, source)
                destination, content = agent_output(harness, source, overrides, gates=gates, scripts=scripts)
                warnings.extend(gate_enforcement_warnings(harness, item.route, matching_gates(gates, item.route)))
                if harness == "pi":
                    warnings.append(
                        f"{harness}: agent '{source.stem}' exported as a skill fallback; isolated subagent/model behavior is not preserved"
                    )
                    if not is_active_agents:
                        warnings.append(
                            f"pi: skipped .agents/skills/awd-agent-{source.stem} because '{active_agents_harness}' is the active .agents/ harness"
                        )
                        continue
                    fallback_skills[destination.relative_to(LEGACY_CANONICAL_SKILLS)] = content.encode("utf-8")
                outputs[destination] = content.encode("utf-8")

        for item in commands:
            source = item.source
            destination, content = command_output(harness, source, gates=gates, scripts=scripts)
            warnings.extend(gate_enforcement_warnings(harness, item.route, matching_gates(gates, item.route)))
            if harness in ("codex", "antigravity") and not is_active_agents:
                warnings.append(
                    f"{harness}: skipped .agents/skills/awd-command-{source.stem} because '{active_agents_harness}' is the active .agents/ harness"
                )
                continue
            outputs[destination] = content.encode("utf-8")
            if harness == "codex":
                warnings.append(f"{harness}: command '{source.stem}' exported as a skill fallback")
            elif harness == "antigravity":
                warnings.append(
                    f"{harness}: command '{source.stem}' exported as a skill fallback; "
                    f"invoke it as /awd-command-{source.stem}"
                )
                if "$ARGUMENTS" in content:
                    warnings.append(
                        f"{harness}: review $ARGUMENTS in skill fallback '{source.stem}'; "
                        "Antigravity does not document command-style placeholder expansion"
                    )
            elif harness == "pi":
                warnings.append(f"{harness}: command '{source.stem}' exported as a prompt template")
                if "$ARGUMENTS" in content:
                    warnings.append(f"{harness}: review argument placeholders in prompt '{source.stem}'")
            elif harness == "github-copilot":
                warnings.append(f"{harness}: command '{source.stem}' exported as a prompt file, not a slash command")
                try:
                    relative = destination.relative_to(LEGACY_CANONICAL_SKILLS)
                except ValueError:
                    pass
                else:
                    fallback_skills[relative] = content.encode("utf-8")

    for harness in harnesses:
        if harness in AGENTS_DIR_HARNESSES and harness != active_agents_harness:
            continue
        outputs.update(skill_outputs(harness, skills_dir, exclusions=exclusions, gates=gates, scripts=scripts))
        for item in skills:
            skill_name = str(item.frontmatter.get("name") or item.name)
            skill_route = f"skill/{skill_name}"
            warnings.extend(gate_enforcement_warnings(harness, skill_route, matching_gates(gates, skill_route)))
    for harness in harnesses:
        if harness in ("claude-code", "cursor"):
            root = Path(".claude/skills") if harness == "claude-code" else Path(".cursor/skills")
            for relative, content in fallback_skills.items():
                outputs[root / relative] = content
    return outputs, warnings
