"""Filesystem, YAML, template, and .gitignore helpers."""

import shutil
from pathlib import Path

import yaml

from .errors import WorkflowError


def load_yaml(path):
    """Load a YAML file safely, raising WorkflowError on missing or invalid input."""
    if not path.is_file():
        raise WorkflowError(f"file not found: {path}")
    try:
        with path.open(encoding="utf-8") as handle:
            return yaml.safe_load(handle) or {}
    except yaml.YAMLError as error:
        raise WorkflowError(f"invalid YAML in {path}: {error}") from error


def write_template(template, target, file_name, force):
    """Copy a bundled template into target/file_name unless it exists without force."""
    dest = target / file_name
    if dest.exists() and not force:
        raise WorkflowError(f"{dest} already exists (use --force to overwrite)")
    target.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(template, dest)
    return dest


def ensure_gitignore_rules(target, rules_with_comments):
    """Add ignore rules to .gitignore without replacing existing project rules."""
    path = Path(target) / ".gitignore"
    existing = path.read_text(encoding="utf-8") if path.exists() else ""
    existing_rules = {line.strip() for line in existing.splitlines()}
    additions = []
    for comment, rule in rules_with_comments:
        variants = (
            rule,
            rule.rstrip("/"),
            rule.lstrip("/"),
            rule.lstrip("/").rstrip("/"),
        )
        if any(variant in existing_rules for variant in variants):
            continue
        additions.append(f"{comment}\n{rule}\n")
        existing_rules.add(rule)
    if not additions:
        return False
    separator = "" if not existing or existing.endswith(("\n", "\r")) else "\n"
    path.write_text(existing + separator + "".join(additions), encoding="utf-8")
    return True
