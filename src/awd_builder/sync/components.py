"""Typed canonical component model and shared loader."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..core.constants import (
    CANONICAL_AGENTS,
    CANONICAL_COMMANDS,
    CANONICAL_SKILLS,
    NAME_PATTERN,
)
from ..core.errors import WorkflowError
from ..plan.exclusions import is_route_excluded
from .markdown import component_name, markdown_parts


@dataclass(frozen=True)
class Component:
    """A canonical agent, skill, or command loaded from `.awd-builder/canonical/`."""

    kind: str
    name: str
    source: Path
    routes: tuple[str, ...]
    frontmatter: dict[str, Any]
    body: str = ""

    @property
    def route(self) -> str:
        """Return the primary `kind/name` canonical route."""
        return f"{self.kind}/{self.name}"


def _read_markdown(source: Path) -> tuple[dict[str, Any], str]:
    try:
        return markdown_parts(source)
    except (OSError, UnicodeError) as error:
        raise WorkflowError(f"could not read canonical component {source}: {error}") from error


def _load_markdown_kind(
    directory: Path,
    kind: str,
    *,
    exclusions: tuple[str, ...],
    include_set: set[str],
) -> list[Component]:
    if not directory.is_dir():
        return []
    items: list[Component] = []
    for source in sorted(directory.glob("*.md")):
        stem_route = f"{kind}/{source.stem}"
        if exclusions and is_route_excluded(stem_route, exclusions, include_routes=include_set):
            continue
        metadata, body = _read_markdown(source)
        name = component_name(metadata, source)
        name_route = f"{kind}/{name}"
        routes = (stem_route,) if name_route == stem_route else (stem_route, name_route)
        if exclusions and any(
            is_route_excluded(route, exclusions, include_routes=include_set) for route in routes
        ):
            continue
        items.append(
            Component(
                kind=kind,
                name=name,
                source=source,
                routes=routes,
                frontmatter=metadata,
                body=body,
            )
        )
    return items


def _load_skills(
    directory: Path,
    *,
    exclusions: tuple[str, ...],
    include_set: set[str],
    skip_skill_names: set[str],
    validate_skill_names: bool,
) -> list[Component]:
    if not directory.is_dir():
        return []
    items: list[Component] = []
    for source in sorted(directory.rglob("SKILL.md")):
        name = source.parent.name
        if name in skip_skill_names:
            continue
        route = f"skill/{name}"
        if exclusions and is_route_excluded(route, exclusions, include_routes=include_set):
            continue
        metadata, body = _read_markdown(source)
        if validate_skill_names and not NAME_PATTERN.fullmatch(name):
            raise WorkflowError(f"invalid canonical skill ID '{name}' in {source}")
        items.append(
            Component(
                kind="skill",
                name=name,
                source=source,
                routes=(route,),
                frontmatter=metadata,
                body=body,
            )
        )
    return items


def load_canonical_components(
    target: Path | str,
    *,
    exclusions: Iterable[str] = (),
    include_routes: Iterable[str] = (),
    skip_skill_names: Iterable[str] = (),
    validate_skill_names: bool = True,
) -> list[Component]:
    """Load canonical agents, skills, and commands from `target/.awd-builder/canonical/`."""
    root = Path(target)
    excl_tuple = tuple(exclusions)
    include_set = set(include_routes)
    skip_set = set(skip_skill_names)

    agents = _load_markdown_kind(
        root / CANONICAL_AGENTS, "agent", exclusions=excl_tuple, include_set=include_set
    )
    skills = _load_skills(
        root / CANONICAL_SKILLS,
        exclusions=excl_tuple,
        include_set=include_set,
        skip_skill_names=skip_set,
        validate_skill_names=validate_skill_names,
    )
    commands = _load_markdown_kind(
        root / CANONICAL_COMMANDS, "command", exclusions=excl_tuple, include_set=include_set
    )

    items = [*agents, *skills, *commands]
    seen: set[str] = set()
    for item in items:
        if item.route in seen:
            raise WorkflowError(f"duplicate canonical route '{item.route}'")
        seen.add(item.route)
    return items
