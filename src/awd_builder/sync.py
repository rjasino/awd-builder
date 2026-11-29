"""Sync canonical `.awd-builder/canonical` workflow components to selected agent harnesses."""

import hashlib
import json
import re
import shutil
import sys
from pathlib import Path, PureWindowsPath

import yaml

from .lib import (
    AGENTS_DIR_HARNESSES,
    ANTIGRAVITY_AGENT_MODELS,
    APP_PLAN_FILE,
    CANONICAL_AGENTS,
    CANONICAL_COMMANDS,
    CANONICAL_ROOT,
    CANONICAL_SKILLS,
    LEGACY_CANONICAL_AGENTS,
    LEGACY_CANONICAL_COMMANDS,
    LEGACY_CANONICAL_SKILLS,
    NAME_PATTERN,
    PLAN_FILE,
    WorkflowError,
    check_opencode_model,
    is_route_excluded,
    load_plan,
    resolve_active_agents_harness,
    workflow_harnesses,
    workflow_sync_exclusions,
)

SYNC_MANIFEST = Path(".awd-builder/sync-manifest.json")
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
INTERNAL_FALLBACK_SKILL_PREFIXES = ("awd-agent-", "awd-command-")
SPEC_KIT_INTEGRATIONS = {
    "opencode": "opencode",
    "claude-code": "claude",
    "codex": "codex",
    "github-copilot": "copilot",
    "pi": "pi",
    "cursor": "cursor-agent",
}


def _markdown_parts(path):
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---\n", 4)
    if end < 0:
        return {}, text
    try:
        metadata = yaml.safe_load(text[4:end]) or {}
    except yaml.YAMLError as error:
        raise WorkflowError(f"invalid YAML frontmatter in {path}: {error}") from error
    if not isinstance(metadata, dict):
        raise WorkflowError(f"frontmatter in {path} must be a YAML mapping")
    body = text[end + len("\n---\n"):]
    return metadata, body.lstrip("\n")


def _yaml_frontmatter(metadata, body):
    lines = ["---"]
    for key, value in metadata.items():
        if value is None:
            continue
        lines.append(f"{key}: {json.dumps(value, ensure_ascii=False)}")
    lines.extend(("---", body.rstrip(), ""))
    return "\n".join(lines)


def _toml_key(value):
    value = str(value)
    if re.fullmatch(r"[A-Za-z0-9_-]+", value):
        return value
    return json.dumps(value, ensure_ascii=False)


def _toml_value(value):
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return repr(value)
    if isinstance(value, list):
        return "[" + ", ".join(_toml_value(item) for item in value) + "]"
    if isinstance(value, dict):
        fields = [
            f"{_toml_key(key)} = {_toml_value(item)}"
            for key, item in value.items()
            if item is not None
        ]
        return "{ " + ", ".join(fields) + " }"
    raise WorkflowError(f"unsupported value in Codex agent override: {value!r}")


def _validate_override_value(value, path, ancestors=None):
    if value is None or isinstance(value, (str, bool, int, float)):
        return
    if isinstance(value, list):
        ancestors = ancestors or set()
        if id(value) in ancestors:
            raise WorkflowError(f"agent override {path} cannot contain recursive YAML values")
        ancestors.add(id(value))
        for item in value:
            _validate_override_value(item, path, ancestors)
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
            _validate_override_value(item, path, ancestors)
        ancestors.remove(id(value))
        return
    raise WorkflowError(
        f"agent override {path} values must be YAML scalars, lists, or mappings"
    )


def _agent_overrides(target, harness, source):
    metadata, _ = _markdown_parts(source)
    name = _component_name(metadata, source)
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
        _validate_override_value(value, path)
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
        _validate_antigravity_overrides(overrides, path)
    return overrides


def _validate_antigravity_overrides(overrides, path):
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


def _merge_metadata(metadata, overrides):
    merged = dict(metadata)
    for key, value in overrides.items():
        if value is None:
            merged.pop(key, None)
        else:
            merged[key] = value
    return merged


def _description(metadata, path):
    return str(metadata.get("description") or path.stem.replace("-", " ")).strip()


def _component_name(metadata, path):
    name = str(metadata.get("name") or path.stem)
    if not NAME_PATTERN.fullmatch(name):
        raise WorkflowError(f"invalid component name '{name}' in {path}")
    return name


def _agent_output(harness, source, overrides=None):
    overrides = overrides or {}
    metadata, body = _markdown_parts(source)
    name = _component_name(metadata, source)
    description = _description(metadata, source)
    model = metadata.get("model")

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
        return Path(".claude/agents") / f"{name}.md", _yaml_frontmatter(
            _merge_metadata(fields, overrides), body
        )
    if harness == "opencode":
        fields = {"description": description, "mode": "subagent"}
        if model:
            check_opencode_model(model, f"'model' in {source}")
            fields["model"] = model
        return Path(".opencode/agents") / f"{name}.md", _yaml_frontmatter(
            _merge_metadata(fields, overrides), body
        )
    if harness == "codex":
        fields = {
            "name": name,
            "description": description,
            "developer_instructions": body,
        }
        if model:
            fields["model"] = model
        fields = _merge_metadata(fields, overrides)
        lines = [f"{_toml_key(key)} = {_toml_value(value)}" for key, value in fields.items()]
        return Path(".codex/agents") / f"{name}.toml", "\n".join(lines) + "\n"
    if harness == "github-copilot":
        fields = {"name": name, "description": description}
        if model:
            fields["model"] = model
        return Path(".github/agents") / f"{name}.agent.md", _yaml_frontmatter(
            _merge_metadata(fields, overrides), body
        )
    if harness == "cursor":
        fields = {"name": name, "description": description}
        if model:
            fields["model"] = model
        return Path(".cursor/agents") / f"{name}.md", _yaml_frontmatter(
            _merge_metadata(fields, overrides), body
        )
    if harness == "antigravity":
        fields = {"name": name, "description": description}
        if model:
            fields["model"] = model
        return Path(".agents/agents") / f"{name}.md", _yaml_frontmatter(
            _merge_metadata(fields, overrides), body
        )
    return _fallback_skill("agent", name, description, body, overrides)


def _command_output(harness, source):
    metadata, body = _markdown_parts(source)
    name = _component_name(metadata, source)
    description = _description(metadata, source)

    if harness in ("claude-code", "cursor"):
        directory = ".claude/commands" if harness == "claude-code" else ".cursor/commands"
        return Path(directory) / f"{name}.md", _yaml_frontmatter({"description": description}, body)
    if harness == "opencode":
        return Path(".opencode/commands") / f"{name}.md", _yaml_frontmatter(
            {"description": description}, body
        )
    if harness == "github-copilot":
        return Path(".github/prompts") / f"{name}.prompt.md", _yaml_frontmatter(
            {"name": name, "description": description}, body
        )
    if harness == "pi":
        return Path(".pi/prompts") / f"{name}.md", body.rstrip() + "\n"
    return _fallback_skill("command", name, description, body)


def _fallback_skill(kind, name, description, body, overrides=None):
    skill_name = f"awd-{kind}-{name}"
    metadata = _merge_metadata({"name": skill_name, "description": description}, overrides or {})
    skill = _yaml_frontmatter(metadata, body)
    return Path(".agents/skills") / skill_name / "SKILL.md", skill


def _is_component_excluded(kind, source, exclusions):
    if not exclusions:
        return False
    if is_route_excluded(f"{kind}/{source.stem}", exclusions):
        return True
    metadata, _ = _markdown_parts(source)
    name = _component_name(metadata, source)
    return is_route_excluded(f"{kind}/{name}", exclusions)


def _skill_outputs(harness, source_dir, *, exclusions=()):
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
                metadata, body = _markdown_parts(source)
                if "name" in metadata and "description" in metadata:
                    data = _yaml_frontmatter(metadata, body).encode("utf-8")
            outputs[destination] = data
    return outputs


def build_outputs(target, harnesses, *, active_agents_harness=None, exclusions=()):
    outputs = {}
    warnings = []
    skills_dir = target / CANONICAL_SKILLS
    agents_dir = target / CANONICAL_AGENTS
    commands_dir = target / CANONICAL_COMMANDS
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
                if _is_component_excluded("agent", source, exclusions):
                    continue
                overrides = _agent_overrides(target, harness, source)
                destination, content = _agent_output(harness, source, overrides)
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
            if _is_component_excluded("command", source, exclusions):
                continue
            destination, content = _command_output(harness, source)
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
        outputs.update(_skill_outputs(harness, skills_dir, exclusions=exclusions))
    for harness in harnesses:
        if harness in ("claude-code", "cursor"):
            root = Path(".claude/skills") if harness == "claude-code" else Path(".cursor/skills")
            for relative, content in fallback_skills.items():
                outputs[root / relative] = content
    return outputs, warnings


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _load_manifest(path):
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise WorkflowError(f"could not read sync manifest {path}: {error}") from error
    if not isinstance(data, dict) or not isinstance(data.get("files", {}), dict):
        raise WorkflowError(f"invalid sync manifest: {path}")
    return data.get("files", {})


def _manifest_outputs(target, files):
    """Return safe paths recorded as generated outputs in a sync manifest."""
    target = Path(target).resolve()
    outputs = []
    for relative in files:
        if not isinstance(relative, str):
            raise WorkflowError("invalid sync manifest: output paths must be strings")
        portable = relative.replace("\\", "/")
        windows_path = PureWindowsPath(relative)
        path = Path(portable)
        if (
            not portable
            or path.is_absolute()
            or windows_path.is_absolute()
            or windows_path.drive
            or ".." in path.parts
            or path.as_posix() == SYNC_MANIFEST.as_posix()
        ):
            raise WorkflowError(f"invalid sync manifest output path: {relative!r}")

        destination = target / path
        try:
            destination.resolve().relative_to(target)
        except (OSError, RuntimeError, ValueError) as error:
            raise WorkflowError(f"unsafe sync manifest output path: {relative!r}") from error
        if destination.exists() and destination.is_dir() and not destination.is_symlink():
            raise WorkflowError(
                f"sync reset only removes files, but manifest path is a directory: {destination}"
            )
        outputs.append((path.as_posix(), destination))
    return outputs


def adopt_existing_files(target, relative_paths):
    """Mark legacy outputs as managed after their contents are imported canonically."""
    target = Path(target)
    manifest_path = target / SYNC_MANIFEST
    files = _load_manifest(manifest_path)
    updated = dict(files)
    for relative in relative_paths:
        path = target / relative
        if path.is_file():
            updated[Path(relative).as_posix()] = _digest(path.read_bytes())
    if updated == files:
        return
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps({"version": 1, "files": updated}, indent=2) + "\n", encoding="utf-8")


def ensure_canonical_layout(target, *, dry_run=False, exclusions=()):
    """Migrate legacy `.agents/` canonical workflow files to `.awd-builder/canonical/` once."""
    target = Path(target).resolve()
    canonical_root = target / CANONICAL_ROOT
    if canonical_root.exists():
        return False

    legacy_dirs = (
        (LEGACY_CANONICAL_AGENTS, CANONICAL_AGENTS),
        (LEGACY_CANONICAL_COMMANDS, CANONICAL_COMMANDS),
        (LEGACY_CANONICAL_SKILLS, CANONICAL_SKILLS),
    )
    if not any((target / legacy_dir).is_dir() for legacy_dir, _ in legacy_dirs):
        return False

    if dry_run:
        print(f"Would migrate legacy .agents/ canonical files to {CANONICAL_ROOT.as_posix()}")
        return True

    adopted = []
    for legacy_rel, canonical_rel in legacy_dirs:
        src_dir = target / legacy_rel
        dst_dir = target / canonical_rel
        if not src_dir.is_dir():
            continue
        if legacy_rel == LEGACY_CANONICAL_SKILLS:
            for entry in sorted(src_dir.iterdir()):
                if not entry.is_dir():
                    continue
                if entry.name.startswith(INTERNAL_FALLBACK_SKILL_PREFIXES):
                    for file_path in entry.rglob("*"):
                        if file_path.is_file():
                            adopted.append(file_path.relative_to(target).as_posix())
                    continue
                if exclusions and is_route_excluded(f"skill/{entry.name}", exclusions):
                    continue
                dst_skill = dst_dir / entry.name
                dst_skill.mkdir(parents=True, exist_ok=True)
                for file_path in entry.rglob("*"):
                    if file_path.is_file():
                        rel = file_path.relative_to(entry)
                        target_file = dst_skill / rel
                        target_file.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copyfile(file_path, target_file)
                        adopted.append(file_path.relative_to(target).as_posix())
        else:
            kind = "agent" if legacy_rel == LEGACY_CANONICAL_AGENTS else "command"
            dst_dir.mkdir(parents=True, exist_ok=True)
            for file_path in sorted(src_dir.glob("*.md")):
                if file_path.is_file():
                    if exclusions and _is_component_excluded(kind, file_path, exclusions):
                        continue
                    shutil.copyfile(file_path, dst_dir / file_path.name)
                    adopted.append(file_path.relative_to(target).as_posix())

    adopt_existing_files(target, adopted)
    print(f"  migrated legacy .agents/ canonical files to {CANONICAL_ROOT.as_posix()}")
    return True


def sync_workflow(
    target, harnesses, *, force=False, reset=False, active_agents_harness=None, exclusions=()
):
    """Materialize canonical components, refusing to overwrite unmanaged edits."""
    target = Path(target).resolve()
    ensure_canonical_layout(target, exclusions=exclusions)
    try:
        outputs, warnings = build_outputs(
            target,
            harnesses,
            active_agents_harness=active_agents_harness,
            exclusions=exclusions,
        )
    except OSError as error:
        raise WorkflowError(f"could not read canonical workflow files in {target}: {error}") from error
    manifest_path = target / SYNC_MANIFEST
    previous = _load_manifest(manifest_path)
    managed_outputs = _manifest_outputs(target, previous) if reset else []
    conflicts = []
    for relative, data in outputs.items():
        destination = target / relative
        if not destination.exists():
            continue
        try:
            current = destination.read_bytes()
        except OSError as error:
            raise WorkflowError(f"could not inspect sync target {destination}: {error}") from error
        if current == data:
            continue
        previous_hash = previous.get(relative.as_posix())
        if reset and relative.as_posix() in previous:
            continue
        if not force and (not previous_hash or _digest(current) != previous_hash):
            conflicts.append(relative.as_posix())
    if conflicts:
        raise WorkflowError(
            "sync would overwrite unmanaged or locally modified files: "
            f"{', '.join(conflicts)} (edit the canonical .awd-builder/canonical source, or rerun with --force)"
        )

    if reset:
        for _, destination in managed_outputs:
            if destination.is_file() or destination.is_symlink():
                try:
                    destination.unlink()
                except OSError as error:
                    raise WorkflowError(f"could not remove managed sync output {destination}: {error}") from error
        previous = {}

    updated = dict(previous)
    for relative, data in outputs.items():
        destination = target / relative
        try:
            if destination.exists() and destination.read_bytes() == data:
                updated[relative.as_posix()] = _digest(data)
                continue
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(data)
        except OSError as error:
            raise WorkflowError(f"could not write sync target {destination}: {error}") from error
        updated[relative.as_posix()] = _digest(data)

    manifest_text = json.dumps({"version": 1, "files": updated}, indent=2) + "\n"
    try:
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        if not manifest_path.exists() or manifest_path.read_text(encoding="utf-8") != manifest_text:
            manifest_path.write_text(manifest_text, encoding="utf-8")
    except OSError as error:
        raise WorkflowError(f"could not write sync manifest {manifest_path}: {error}") from error
    print(f"  synced {len(outputs)} file(s) for: {', '.join(harnesses)}")
    for warning in dict.fromkeys(warnings):
        print(f"  warning: {warning}")


def run(args):
    target = Path(args.path).resolve()
    try:
        plan_path = target / args.plan
        if Path(args.plan).name == APP_PLAN_FILE:
            from .app import load_app_plan, app_harnesses

            plan = load_app_plan(plan_path)
            harnesses = app_harnesses(plan)
            if not harnesses:
                raise WorkflowError("this app plan uses a custom Spec Kit integration without an awd-builder sync adapter")
            active_agents_harness = resolve_active_agents_harness(target, harnesses)
            exclusions = workflow_sync_exclusions(plan)
        else:
            plan = load_plan(plan_path)
            harnesses = workflow_harnesses(plan)
            active_agents_harness = resolve_active_agents_harness(target, harnesses, plan)
            exclusions = workflow_sync_exclusions(plan)
        if args.dry_run:
            ensure_canonical_layout(target, dry_run=True, exclusions=exclusions)
            outputs, warnings = build_outputs(
                target,
                harnesses,
                active_agents_harness=active_agents_harness,
                exclusions=exclusions,
            )
            if args.reset:
                managed_outputs = _manifest_outputs(target, _load_manifest(target / SYNC_MANIFEST))
                print(f"Would reset {len(managed_outputs)} manifest-tracked output path(s):")
                for relative, destination in managed_outputs:
                    missing = " (already missing)" if not destination.exists() and not destination.is_symlink() else ""
                    print(f"  {relative}{missing}")
            print(f"Would sync {len(outputs)} file(s) for: {', '.join(harnesses)}")
            for warning in dict.fromkeys(warnings):
                print(f"  warning: {warning}")
            return 0
        sync_workflow(
            target,
            harnesses,
            force=args.force,
            reset=args.reset,
            active_agents_harness=active_agents_harness,
            exclusions=exclusions,
        )
    except (WorkflowError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    return 0


def register(subparsers):
    parser = subparsers.add_parser("sync", help="sync canonical .awd-builder/canonical workflow files to selected harnesses")
    parser.add_argument("path", nargs="?", default=".", help="project folder (default: current folder)")
    parser.add_argument("--plan", default=PLAN_FILE, help="workflow plan file (use app-workflow-plan.yaml for app plans)")
    parser.add_argument("--force", action="store_true", help="overwrite unmanaged or locally modified target files")
    parser.add_argument("--dry-run", action="store_true", help="show planned sync outputs without changing files")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="remove manifest-tracked outputs, then regenerate from canonical files",
    )
    parser.set_defaults(func=run)
