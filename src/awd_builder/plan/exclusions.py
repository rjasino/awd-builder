"""Plan extraction helpers for harnesses, components, external skills, and exclusions."""

from fnmatch import fnmatchcase

from ..core.constants import (
    DEFAULT_EXCLUDED_ROUTES,
    DEFAULT_EXTERNAL_SKILLS,
    EVAL_ROUTE_PATTERN,
    ITEM_KINDS,
    NAME_PATTERN,
    WORKFLOW_HARNESS_NAMES,
)
from ..core.errors import WorkflowError


def workflow_route_exclusions(plan, section):
    """Return canonical route exclusion patterns configured under a plan section."""
    settings = plan.get(section, {})
    if settings is None:
        settings = {}
    if not isinstance(settings, dict):
        raise WorkflowError(f"'{section}' must be a mapping")
    if not all(isinstance(key, str) for key in settings):
        raise WorkflowError(f"'{section}' setting names must be strings")
    unsupported = sorted(set(settings) - {"exclude"})
    if unsupported:
        raise WorkflowError(
            f"unsupported '{section}' setting(s): {', '.join(map(str, unsupported))}; "
            "currently supported: exclude"
        )
    exclusions = settings.get("exclude", [])
    if exclusions is None:
        exclusions = []
    if not isinstance(exclusions, list) or not all(isinstance(route, str) for route in exclusions):
        raise WorkflowError(f"'{section}.exclude' must be a list of routes such as skill/spec-kit")
    invalid = [route for route in exclusions if not EVAL_ROUTE_PATTERN.fullmatch(route)]
    if invalid:
        raise WorkflowError(
            f"'{section}.exclude' routes must use agent/<pattern>, "
            "skill/<pattern>, or command/<pattern> with lowercase kebab-case or * / ? wildcards; "
            f"invalid: {', '.join(map(str, invalid))}"
        )
    if len(set(exclusions)) != len(exclusions):
        raise WorkflowError(f"'{section}.exclude' must not contain duplicate routes")
    return tuple(exclusions)


def _default_excluded_routes(plan):
    """Return built-in default route exclusions (eval-creator and external skills)."""
    external = workflow_external_skills(plan) if plan is not None else DEFAULT_EXTERNAL_SKILLS
    routes = [*DEFAULT_EXCLUDED_ROUTES, *(f"skill/{skill}" for _, skill in external)]
    return tuple(dict.fromkeys(routes))


def _merge_exclusions(defaults, configured):
    """Merge default and user-configured exclusion patterns without duplicates."""
    return tuple(dict.fromkeys((*defaults, *configured)))


def workflow_explicit_eval_exclusions(plan):
    """Return user-configured canonical route patterns from `evals.exclude`."""
    return workflow_route_exclusions(plan, "evals")


def workflow_eval_exclusions(plan):
    """Return canonical route IDs excluded from this workflow's routing evals."""
    return _merge_exclusions(_default_excluded_routes(plan), workflow_explicit_eval_exclusions(plan))


def workflow_explicit_sync_exclusions(plan):
    """Return user-configured canonical route patterns from `sync.exclude`."""
    return workflow_route_exclusions(plan, "sync")


def workflow_sync_exclusions(plan):
    """Return canonical route patterns excluded from syncing to harnesses."""
    return _merge_exclusions(_default_excluded_routes(plan), workflow_explicit_sync_exclusions(plan))


def workflow_external_skills(plan):
    """Return (repo, skill) pairs to install during scaffold, defaulting to built-in external skills."""
    if "external_skills" not in plan or plan.get("external_skills") is None:
        return DEFAULT_EXTERNAL_SKILLS
    entries = plan["external_skills"]
    if not isinstance(entries, list):
        raise WorkflowError("'external_skills' must be a list of {repo, skill} mappings")
    result = []
    seen_skills = set()
    for entry in entries:
        if not isinstance(entry, dict):
            raise WorkflowError("each entry in 'external_skills' must be a mapping with 'repo' and 'skill'")
        unsupported = sorted(set(entry) - {"repo", "skill"})
        if unsupported:
            raise WorkflowError(
                f"unsupported 'external_skills' key(s): {', '.join(map(str, unsupported))}; "
                "supported keys: repo, skill"
            )
        repo = entry.get("repo")
        skill = entry.get("skill")
        if not isinstance(repo, str) or not repo.strip() or any(ch.isspace() for ch in repo.strip()):
            raise WorkflowError("each 'external_skills' entry needs a valid 'repo' such as anthropics/skills")
        if not isinstance(skill, str) or not NAME_PATTERN.fullmatch(skill):
            raise WorkflowError("each 'external_skills' entry needs a kebab-case 'skill' name")
        if skill in seen_skills:
            raise WorkflowError(f"'external_skills' must not contain duplicate skill '{skill}'")
        seen_skills.add(skill)
        result.append((repo.strip(), skill))
    return tuple(result)


def is_route_excluded(route, exclusions, *, include_routes=()):
    """Return True when a canonical route matches an exclusion pattern and is not explicitly included."""
    if route in include_routes:
        return False
    return any(fnmatchcase(route, pattern) for pattern in exclusions)


def is_eval_route_excluded(route, exclusions, *, include_routes=()):
    """Return True when a canonical route matches an exclusion pattern and is not explicitly included."""
    return is_route_excluded(route, exclusions, include_routes=include_routes)


def components(plan):
    """Yield (kind, item) for every agent, skill and command, with kind singular."""
    for kind in ITEM_KINDS:
        for item in plan.get(kind) or []:
            yield kind[:-1], item


def workflow_harnesses(plan):
    """Return output harnesses, with legacy `tool` plans mapped to one harness."""
    harnesses = plan.get("harnesses")
    if harnesses is None:
        tool = plan.get("tool")
        return [tool] if tool in WORKFLOW_HARNESS_NAMES else []
    if not isinstance(harnesses, list):
        raise WorkflowError("'harnesses' must be a list")
    invalid = [name for name in harnesses if name not in WORKFLOW_HARNESS_NAMES]
    if invalid:
        raise WorkflowError(
            f"unsupported harness(es): {', '.join(map(str, invalid))}; "
            f"choose from: {', '.join(WORKFLOW_HARNESS_NAMES)}"
        )
    if len(set(harnesses)) != len(harnesses):
        raise WorkflowError("'harnesses' must not contain duplicates")
    return harnesses


def workflow_generator(plan):
    """Return the CLI used to author canonical components."""
    return plan.get("generator") or plan.get("tool") or "claude-code"


def workflow_sop(plan):
    """Return the optional SOP specification mapping from a workflow plan, or None."""
    sop = plan.get("sop")
    return sop if isinstance(sop, dict) else None


def component_sop_steps(item):
    """Return the tuple of SOP step IDs linked to a component, script, or gate."""
    steps = item.get("sop_steps") if isinstance(item, dict) else None
    if not isinstance(steps, list):
        return ()
    return tuple(str(step) for step in steps if isinstance(step, str) and step.strip())
