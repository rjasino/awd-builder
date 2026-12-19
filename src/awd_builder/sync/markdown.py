"""Markdown frontmatter, YAML, and TOML formatting helpers."""

import json
import re
from pathlib import Path

import yaml

from ..core.constants import NAME_PATTERN
from ..core.errors import WorkflowError


def markdown_parts(path):
    """Split a Markdown file into (frontmatter_dict, body_str)."""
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


def yaml_frontmatter(metadata, body):
    """Serialize metadata and body back into frontmatter-prefixed Markdown."""
    lines = ["---"]
    for key, value in metadata.items():
        if value is None:
            continue
        lines.append(f"{key}: {json.dumps(value, ensure_ascii=False)}")
    lines.extend(("---", body.rstrip(), ""))
    return "\n".join(lines)


def toml_key(value):
    """Format a TOML key, quoting if needed."""
    value = str(value)
    if re.fullmatch(r"[A-Za-z0-9_-]+", value):
        return value
    return json.dumps(value, ensure_ascii=False)


def toml_value(value):
    """Format a Python value as a TOML literal."""
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return repr(value)
    if isinstance(value, list):
        return "[" + ", ".join(toml_value(item) for item in value) + "]"
    if isinstance(value, dict):
        fields = [
            f"{toml_key(key)} = {toml_value(item)}"
            for key, item in value.items()
            if item is not None
        ]
        return "{ " + ", ".join(fields) + " }"
    raise WorkflowError(f"unsupported value in Codex agent override: {value!r}")


def component_description(metadata, path):
    """Return the component description from frontmatter or filename stem."""
    return str(metadata.get("description") or path.stem.replace("-", " ")).strip()


def component_name(metadata, path):
    """Return and validate the kebab-case component name from frontmatter or stem."""
    name = str(metadata.get("name") or path.stem)
    if not NAME_PATTERN.fullmatch(name):
        raise WorkflowError(f"invalid component name '{name}' in {path}")
    return name


def component_routes(kind, path):
    """Yield candidate canonical routes for a component file (stem first, then frontmatter name)."""
    path = Path(path)
    if kind == "skill":
        yield f"skill/{path.parent.name}"
        return
    stem_route = f"{kind}/{path.stem}"
    yield stem_route
    metadata, _ = markdown_parts(path)
    name_route = f"{kind}/{component_name(metadata, path)}"
    if name_route != stem_route:
        yield name_route
