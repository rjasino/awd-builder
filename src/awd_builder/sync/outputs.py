"""Render canonical agents, commands, and skills into harness-specific outputs."""

from pathlib import Path

from ..core.constants import (
    AGENTS_DIR_HARNESSES,
    CANONICAL_AGENTS,
    CANONICAL_COMMANDS,
    CANONICAL_SKILLS,
    LEGACY_CANONICAL_SKILLS,
)
from ..core.errors import WorkflowError
from ..core.harnesses import resolve_active_agents_harness
from ..plan.exclusions import is_route_excluded
from ..plan.validation import check_opencode_model
from .gates import (
    append_gate_instructions,
    gate_enforcement_warnings,
    load_canonical_gates,
    load_canonical_scripts,
    matching_gates,
)
from .markdown import (
    component_description,
    component_name,
    markdown_parts,
    toml_key,
    toml_value,
    yaml_frontmatter,
)
from .overrides import agent_overrides, merge_metadata

INTERNAL_FALLBACK_SKILL_PREFIXES = ("awd-agent-", "awd-command-")
SPEC_KIT_INTEGRATIONS = {
    "opencode": "opencode",
    "claude-code": "claude",
    "codex": "codex",
    "github-copilot": "copilot",
    "pi": "pi",
    "cursor": "cursor-agent",
}


def agent_output(harness, source, overrides=None, *, gates=(), scripts=None):
    """Render one canonical agent file for the target harness."""
    overrides = overrides or {}
    metadata, body = markdown_parts(source)
    name = component_name(metadata, source)
    description = component_description(metadata, source)
    model = metadata.get("model")
    body = append_gate_instructions(body, matching_gates(gates, f"agent/{name}"), scripts or {})

    if harness == "claude-code":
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
        return Path(".claude/agents") / f"{name}.md", yaml_frontmatter(
            merge_metadata(fields, overrides), body
        )
    if harness == "opencode":
        fields = {"description": description, "mode": "subagent"}
        if model:
            check_opencode_model(model, f"'model' in {source}")
            fields["model"] = model
        return Path(".opencode/agents") / f"{name}.md", yaml_frontmatter(
            merge_metadata(fields, overrides), body
        )
    if harness == "codex":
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
    if harness == "github-copilot":
        fields = {"name": name, "description": description}
        if model:
            fields["model"] = model
        return Path(".github/agents") / f"{name}.agent.md", yaml_frontmatter(
            merge_metadata(fields, overrides), body
        )
    if harness == "cursor":
        fields = {"name": name, "description": description}
        if model:
            fields["model"] = model
        return Path(".cursor/agents") / f"{name}.md", yaml_frontmatter(
            merge_metadata(fields, overrides), body
        )
    if harness == "antigravity":
        fields = {"name": name, "description": description}
        if model:
            fields["model"] = model
        return Path(".agents/agents") / f"{name}.md", yaml_frontmatter(
            merge_metadata(fields, overrides), body
        )
    return fallback_skill("agent", name, description, body, overrides)


def command_output(harness, source, *, gates=(), scripts=None):
    """Render one canonical command file for the target harness."""
    metadata, body = markdown_parts(source)
    name = component_name(metadata, source)
    description = component_description(metadata, source)
    body = append_gate_instructions(body, matching_gates(gates, f"command/{name}"), scripts or {})

    if harness in ("claude-code", "cursor"):
        directory = ".claude/commands" if harness == "claude-code" else ".cursor/commands"
        return Path(directory) / f"{name}.md", yaml_frontmatter({"description": description}, body)
    if harness == "opencode":
        return Path(".opencode/commands") / f"{name}.md", yaml_frontmatter(
            {"description": description}, body
        )
    if harness == "github-copilot":
        return Path(".github/prompts") / f"{name}.prompt.md", yaml_frontmatter(
            {"name": name, "description": description}, body
        )
    if harness == "pi":
        return Path(".pi/prompts") / f"{name}.md", body.rstrip() + "\n"
    return fallback_skill("command", name, description, body)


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
    if is_route_excluded(f"{kind}/{source.stem}", exclusions):
        return True
    metadata, _ = markdown_parts(source)
    name = component_name(metadata, source)
    return is_route_excluded(f"{kind}/{name}", exclusions)


def skill_outputs(harness, source_dir, *, exclusions=(), gates=(), scripts=None):
    """Collect skill output bytes for a harness from canonical skills directory."""
    if harness == "claude-code":
        destination_root = Path(".claude/skills")
    elif harness == "cursor":
        destination_root = Path(".cursor/skills")
    elif harness in AGENTS_DIR_HARNESSES:
        destination_root = Path(".agents/skills")
    else:
        return {}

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
    agents_dir = target / CANONICAL_AGENTS
    commands_dir = target / CANONICAL_COMMANDS
    gates = load_canonical_gates(target)
    scripts = load_canonical_scripts(target)
    fallback_skills = {}
    if active_agents_harness is None:
        active_agents_harness = resolve_active_agents_harness(target, harnesses)

    for harness in harnesses:
        is_active_agents = harness == active_agents_harness
        if harness == "antigravity" and not is_active_agents:
            warnings.append(
                f"antigravity: skipped .agents/ outputs because '{active_agents_harness}' is the active "
                ".agents/ harness (run 'awd-builder switch antigravity' to activate)"
            )
        else:
            agent_sources = sorted(agents_dir.glob("*.md")) if agents_dir.is_dir() else []
            for source in agent_sources:
                if is_component_excluded("agent", source, exclusions):
                    continue
                overrides = agent_overrides(target, harness, source)
                destination, content = agent_output(harness, source, overrides, gates=gates, scripts=scripts)
                agent_route = f"agent/{component_name(markdown_parts(source)[0], source)}"
                warnings.extend(gate_enforcement_warnings(harness, agent_route, matching_gates(gates, agent_route)))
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

        command_sources = sorted(commands_dir.glob("*.md")) if commands_dir.is_dir() else []
        for source in command_sources:
            if is_component_excluded("command", source, exclusions):
                continue
            destination, content = command_output(harness, source, gates=gates, scripts=scripts)
            cmd_route = f"command/{component_name(markdown_parts(source)[0], source)}"
            warnings.extend(gate_enforcement_warnings(harness, cmd_route, matching_gates(gates, cmd_route)))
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

    skill_files = sorted(skills_dir.rglob("SKILL.md")) if skills_dir.is_dir() else []
    for harness in harnesses:
        if harness in AGENTS_DIR_HARNESSES and harness != active_agents_harness:
            continue
        outputs.update(skill_outputs(harness, skills_dir, exclusions=exclusions, gates=gates, scripts=scripts))
        for skill_file in skill_files:
            if exclusions and is_route_excluded(f"skill/{skill_file.parent.name}", exclusions):
                continue
            skill_meta, _ = markdown_parts(skill_file)
            skill_name = str(skill_meta.get("name") or skill_file.parent.name)
            skill_route = f"skill/{skill_name}"
            warnings.extend(gate_enforcement_warnings(harness, skill_route, matching_gates(gates, skill_route)))
    for harness in harnesses:
        if harness in ("claude-code", "cursor"):
            root = Path(".claude/skills") if harness == "claude-code" else Path(".cursor/skills")
            for relative, content in fallback_skills.items():
                outputs[root / relative] = content
    return outputs, warnings
