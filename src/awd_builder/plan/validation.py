"""Validation rules for workflow-plan.yaml."""

from pathlib import Path

from ..core.constants import (
    ANTIGRAVITY_AGENT_MODELS,
    GENERATOR_NAMES,
    ITEM_KINDS,
    NAME_PATTERN,
    OPENCODE_MODEL_PATTERN,
    WORKFLOW_HARNESS_NAMES,
)
from ..core.errors import WorkflowError
from ..core.harnesses import normalize_harness_name
from .exclusions import (
    workflow_eval_exclusions,
    workflow_external_skills,
    workflow_generator,
    workflow_harnesses,
    workflow_sync_exclusions,
)


def validate_plan(plan):
    """Validate a parsed workflow plan dictionary, raising WorkflowError on invalid fields."""
    if not isinstance(plan, dict):
        raise WorkflowError("the plan must be a YAML mapping")
    if not plan.get("name"):
        raise WorkflowError("the plan needs a 'name'")
    harnesses = workflow_harnesses(plan)
    if not harnesses:
        raise WorkflowError(
            f"'harnesses' must contain at least one of: {', '.join(WORKFLOW_HARNESS_NAMES)}"
        )
    generator = workflow_generator(plan)
    if generator not in GENERATOR_NAMES:
        raise WorkflowError(f"'generator' must be one of: {', '.join(GENERATOR_NAMES)}")
    default_harness = plan.get("default_harness")
    if default_harness is not None:
        normalized_default = normalize_harness_name(default_harness)
        if not isinstance(default_harness, str) or normalized_default not in harnesses:
            raise WorkflowError(
                f"'default_harness' must be one of the plan's harnesses: {', '.join(harnesses)}"
            )
    workflow_eval_exclusions(plan)
    workflow_sync_exclusions(plan)
    workflow_external_skills(plan)
    if plan.get("model") is not None:
        if generator == "opencode":
            check_opencode_model(plan["model"], "'model'")
        else:
            check_model(plan["model"], "'model'")

    check_folders(plan.get("folders") or [])

    seen = {}
    for kind in ITEM_KINDS:
        items = plan.get(kind) or []
        if not isinstance(items, list):
            raise WorkflowError(f"'{kind}' must be a list")
        for item in items:
            if not isinstance(item, dict) or not item.get("name") or not item.get("description"):
                raise WorkflowError(f"every entry in '{kind}' needs a 'name' and a 'description'")
            name = str(item["name"])
            if not NAME_PATTERN.match(name):
                raise WorkflowError(f"name '{name}' must be kebab-case, for example code-review")
            if name in seen:
                raise WorkflowError(f"name '{name}' is used more than once ({seen[name]} and {kind})")
            seen[name] = kind
            if item.get("model") is not None:
                if kind != "agents":
                    raise WorkflowError(f"'model' is only supported on agents, not on '{name}' in '{kind}'")
                where = f"'model' of agent '{name}'"
                check_model(item["model"], where)
                if "opencode" in harnesses:
                    check_opencode_model(item["model"], where)
                if "antigravity" in harnesses and item["model"] not in ANTIGRAVITY_AGENT_MODELS:
                    raise WorkflowError(
                        f"{where} must be one of: {', '.join(ANTIGRAVITY_AGENT_MODELS)} "
                        "when targeting Antigravity"
                    )


def check_folders(folders):
    """Validate that plan folders are relative paths inside the project."""
    if not isinstance(folders, list) or not all(isinstance(f, str) and f for f in folders):
        raise WorkflowError("'folders' must be a list of paths")
    for folder in folders:
        if Path(folder).is_absolute() or ".." in Path(folder).parts:
            raise WorkflowError(f"folder '{folder}' must be a relative path inside the project")


def check_model(value, where):
    """Validate a generic non-empty model string."""
    if not isinstance(value, str) or not value.strip():
        raise WorkflowError(f"{where} must be a non-empty string, for example sonnet or opencode-go/claude-haiku-5-5")


def check_opencode_model(value, where):
    """Validate an OpenCode provider/model[#variant] string."""
    check_model(value, where)
    if not OPENCODE_MODEL_PATTERN.fullmatch(value):
        raise WorkflowError(
            f"{where} must use OpenCode's provider/model format with an optional #variant, "
            "for example opencode-go/claude-haiku-5-5"
        )
