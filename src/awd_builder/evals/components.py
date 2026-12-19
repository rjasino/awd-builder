"""Canonical component loading, workspace isolation, and drift detection for evals."""

import hashlib
import json
import shutil
from pathlib import Path

from ..core.constants import (
    CANONICAL_AGENTS,
    CANONICAL_COMMANDS,
    CANONICAL_SKILLS,
    EVAL_FILE,
    LEGACY_CANONICAL_SKILLS,
    NAME_PATTERN,
    PLAN_FILE,
)
from ..core.errors import WorkflowError
from ..plan.exclusions import (
    is_eval_route_excluded,
    workflow_eval_exclusions,
    workflow_generator,
    workflow_harnesses,
)
from ..sync.manifest import SYNC_MANIFEST, load_manifest
from ..sync.markdown import component_name, markdown_parts

# Sync writes agent/command skill fallbacks to the shared Agent Skills directory.
FALLBACK_SKILLS_DIR = LEGACY_CANONICAL_SKILLS

DEFAULT_RESULTS_FILE = "evals/results.json"


def canonical_description(metadata, path, *, required=True):
    """Extract and validate a canonical component's description."""
    description = metadata.get("description")
    if description is None or not str(description).strip():
        if required:
            raise WorkflowError(f"canonical component {path} needs a non-empty description for routing")
        return path.stem.replace("-", " ")
    return str(description).strip()


def canonical_parts(path):
    """Read and parse frontmatter and body from a canonical component file."""
    try:
        return markdown_parts(path)
    except (OSError, UnicodeError) as error:
        raise WorkflowError(f"could not read canonical component {path}: {error}") from error


def generated_fallback_skill_names(target):
    """Find sync-generated skill fallbacks so they are not mistaken for canonical skills."""
    target = Path(target)
    names = set()

    for relative in load_manifest(target / SYNC_MANIFEST):
        if not isinstance(relative, str):
            continue
        parts = Path(relative.replace("\\", "/")).parts
        if (
            len(parts) == 4
            and parts[:2] == FALLBACK_SKILLS_DIR.parts
            and parts[-1] == "SKILL.md"
            and parts[2].startswith(("awd-agent-", "awd-command-"))
        ):
            names.add(parts[2])

    # Also recognize current fallbacks if the project has not yet got a sync manifest.
    for kind, root in (("agent", CANONICAL_AGENTS), ("command", CANONICAL_COMMANDS)):
        for source in sorted((target / root).glob("*.md")):
            metadata, _ = canonical_parts(source)
            name = component_name(metadata, source)
            names.add(f"awd-{kind}-{name}")
    return names


def load_canonical_components(target, plan=None, *, include_routes=()):
    """Load canonical components, excluding sync fallbacks and configured eval exclusions."""
    target = Path(target)
    inventory = []
    agent_items = []
    command_items = []
    exclusions = workflow_eval_exclusions(plan) if plan is not None else ()
    include_set = set(include_routes)

    for source in sorted((target / CANONICAL_AGENTS).glob("*.md")):
        if is_eval_route_excluded(f"agent/{source.stem}", exclusions, include_routes=include_set):
            continue
        metadata, _ = canonical_parts(source)
        name = component_name(metadata, source)
        if is_eval_route_excluded(f"agent/{name}", exclusions, include_routes=include_set):
            continue
        agent_items.append({
            "kind": "agent",
            "name": name,
            "description": canonical_description(metadata, source),
            "path": source,
        })

    for source in sorted((target / CANONICAL_COMMANDS).glob("*.md")):
        if is_eval_route_excluded(f"command/{source.stem}", exclusions, include_routes=include_set):
            continue
        metadata, _ = canonical_parts(source)
        name = component_name(metadata, source)
        if is_eval_route_excluded(f"command/{name}", exclusions, include_routes=include_set):
            continue
        command_items.append({
            "kind": "command",
            "name": name,
            "description": canonical_description(metadata, source, required=False),
            "path": source,
        })

    fallback_skill_names = generated_fallback_skill_names(target)
    inventory.extend(agent_items)
    skills_dir = target / CANONICAL_SKILLS
    for source in sorted(skills_dir.rglob("SKILL.md")) if skills_dir.is_dir() else ():
        if source.parent.name in fallback_skill_names:
            continue
        name = source.parent.name
        if is_eval_route_excluded(f"skill/{name}", exclusions, include_routes=include_set):
            continue
        metadata, _ = canonical_parts(source)
        if not NAME_PATTERN.fullmatch(name):
            raise WorkflowError(f"invalid canonical skill ID '{name}' in {source}")
        inventory.append({
            "kind": "skill",
            "name": name,
            "description": canonical_description(metadata, source),
            "path": source,
        })

    inventory.extend(command_items)

    seen = set()
    for item in inventory:
        route = f"{item['kind']}/{item['name']}"
        if route in seen:
            raise WorkflowError(f"duplicate canonical route '{route}'")
        seen.add(route)
    return inventory


def format_eval_exclusions(plan):
    """Format excluded eval routes as a bulleted list."""
    exclusions = workflow_eval_exclusions(plan)
    return "\n".join(f"- {route}" for route in exclusions) if exclusions else "(none)"


def format_component_catalog(inventory):
    """Format canonical component inventory for routing prompts."""
    if not inventory:
        return "(no canonical agents, skills, or commands found; choose none)"
    return "\n".join(
        f"- {item['kind']}/{item['name']}: {item['description']}"
        for item in inventory
    )


def populate_eval_workspace(
    target,
    workspace,
    plan,
    *,
    evals_path=None,
    results_path=None,
    include_routes=(),
):
    """Copy the eval-visible canonical components into an isolated workspace."""
    target = Path(target)
    workspace = Path(workspace)
    fallback_skill_names = generated_fallback_skill_names(target)
    inventory = load_canonical_components(target, plan, include_routes=include_routes)
    exclusions = workflow_eval_exclusions(plan)
    include_set = set(include_routes)
    skills_source = target / CANONICAL_SKILLS
    excluded_skill_dirs = set()
    if skills_source.is_dir():
        for source in skills_source.rglob("SKILL.md"):
            if is_eval_route_excluded(
                f"skill/{source.parent.name}",
                exclusions,
                include_routes=include_set,
            ):
                excluded_skill_dirs.add(source.parent.relative_to(skills_source))

    try:
        for relative in (CANONICAL_AGENTS, CANONICAL_SKILLS, CANONICAL_COMMANDS):
            source = target / relative
            if source.is_symlink() or (source.is_dir() and any(path.is_symlink() for path in source.rglob("*"))):
                raise WorkflowError(f"canonical directory contains a symlink and cannot be isolated safely: {source}")
            destination = workspace / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            if relative == CANONICAL_SKILLS:
                if source.is_dir():
                    source_root = source.resolve()

                    def ignore_skills(directory, names):
                        directory_relative = Path(directory).resolve().relative_to(source_root)
                        ignored = []
                        for name in names:
                            child_relative = directory_relative / name
                            if child_relative in excluded_skill_dirs:
                                ignored.append(name)
                            elif directory_relative == Path(".") and name in fallback_skill_names:
                                ignored.append(name)
                        return ignored

                    shutil.copytree(source, destination, ignore=ignore_skills)
            else:
                destination.mkdir(parents=True, exist_ok=True)

        for item in inventory:
            if item["kind"] == "skill":
                continue
            source = Path(item["path"])
            destination = workspace / source.relative_to(target)
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, destination)

        # Keep plan metadata only; its component lists can be stale.
        clean_plan = {
            "name": plan["name"],
            "generator": workflow_generator(plan),
            "harnesses": workflow_harnesses(plan),
            "evals": {"exclude": list(workflow_eval_exclusions(plan))},
        }
        plan_copy = workspace / PLAN_FILE
        plan_copy.write_text(json.dumps(clean_plan, indent=2) + "\n", encoding="utf-8")

        for source, relative in (
            (evals_path, Path(EVAL_FILE)),
            (results_path, Path(DEFAULT_RESULTS_FILE)),
        ):
            if source is not None:
                destination = workspace / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, destination)
    except WorkflowError:
        raise
    except OSError as error:
        raise WorkflowError(f"could not prepare isolated eval workspace: {error}") from error


def snapshot_components(target, inventory):
    """Build a SHA-256 snapshot of canonical component files."""
    snapshot = []
    for item in inventory:
        source = Path(item["path"])
        try:
            digest = hashlib.sha256(source.read_bytes()).hexdigest()
            relative = source.relative_to(target).as_posix()
        except (OSError, ValueError) as error:
            raise WorkflowError(f"could not snapshot canonical component {source}: {error}") from error
        snapshot.append({
            "kind": item["kind"],
            "id": item["name"],
            "description": item["description"],
            "path": relative,
            "sha256": digest,
        })
    return snapshot


def component_drift(target, recorded_snapshot, plan=None):
    """Return a list of component keys that differ from the recorded snapshot."""
    if not isinstance(recorded_snapshot, list):
        return ["results do not contain a canonical component snapshot"]
    current = load_canonical_components(target, plan)
    current_snapshot = snapshot_components(target, current)
    try:
        expected = {
            (item["kind"], item["id"], item["path"]): item["sha256"]
            for item in recorded_snapshot
        }
    except (KeyError, TypeError) as error:
        raise WorkflowError("results file has an invalid canonical component snapshot") from error
    actual = {
        (item["kind"], item["id"], item["path"]): item["sha256"]
        for item in current_snapshot
    }
    differences = []
    for key in sorted(set(expected) | set(actual)):
        if expected.get(key) != actual.get(key):
            differences.append("/".join(key))
    return differences
