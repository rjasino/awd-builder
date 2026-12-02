"""Validation rules for workflow-plan.yaml."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ..core.constants import (
    ANTIGRAVITY_AGENT_MODELS,
    EVAL_ROUTE_PATTERN,
    GATE_FAIL_ACTIONS,
    GATE_KINDS,
    GATE_PHASES,
    GENERATOR_NAMES,
    ITEM_KINDS,
    NAME_PATTERN,
    OPENCODE_MODEL_PATTERN,
    SCRIPT_RUNTIMES,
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

    script_names = check_scripts(plan.get("scripts"))
    check_gates(plan.get("gates"), script_names)


def check_scripts(scripts: list[dict[str, Any]] | None) -> set[str]:
    """Validate optional deterministic script definitions and return their names."""
    if scripts is None:
        return set()
    if not isinstance(scripts, list):
        raise WorkflowError("'scripts' must be a list")
    names = set()
    for item in scripts:
        if not isinstance(item, dict) or not item.get("name") or not item.get("description"):
            raise WorkflowError("every entry in 'scripts' needs a 'name' and a 'description'")
        name = str(item["name"])
        if not NAME_PATTERN.match(name):
            raise WorkflowError(f"script name '{name}' must be kebab-case, for example check-payment")
        if name in names:
            raise WorkflowError(f"script name '{name}' is defined more than once")
        names.add(name)
        runtime = item.get("runtime", "python")
        if runtime not in SCRIPT_RUNTIMES:
            raise WorkflowError(
                f"script '{name}' runtime must be one of: {', '.join(SCRIPT_RUNTIMES)}"
            )
        for schema_key in ("input_schema", "output_schema"):
            schema = item.get(schema_key)
            if schema is not None and not isinstance(schema, dict):
                raise WorkflowError(f"script '{name}' '{schema_key}' must be a mapping")
    return names


def check_gates(gates: list[dict[str, Any]] | None, script_names: set[str]) -> None:
    """Validate optional deterministic and approval gate definitions."""
    if gates is None:
        return
    if not isinstance(gates, list):
        raise WorkflowError("'gates' must be a list")
    names = set()
    for item in gates:
        if not isinstance(item, dict) or not item.get("name") or not item.get("kind"):
            raise WorkflowError("every entry in 'gates' needs a 'name' and a 'kind'")
        name = str(item["name"])
        if not NAME_PATTERN.match(name):
            raise WorkflowError(f"gate name '{name}' must be kebab-case, for example require-paid-order")
        if name in names:
            raise WorkflowError(f"gate name '{name}' is defined more than once")
        names.add(name)
        kind = item["kind"]
        if kind not in GATE_KINDS:
            raise WorkflowError(f"gate '{name}' kind must be one of: {', '.join(GATE_KINDS)}")
        if kind == "script":
            script = item.get("script")
            if not script or not isinstance(script, str):
                raise WorkflowError(f"script gate '{name}' must specify 'script'")
            if script_names and script not in script_names:
                raise WorkflowError(f"gate '{name}' references unknown script '{script}'")
        applies_to = item.get("applies_to")
        if not isinstance(applies_to, list) or not applies_to:
            raise WorkflowError(f"gate '{name}' must define a non-empty 'applies_to' route list")
        for route in applies_to:
            if not isinstance(route, str) or not EVAL_ROUTE_PATTERN.fullmatch(route):
                raise WorkflowError(
                    f"gate '{name}' applies_to route '{route}' must look like agent/<name> or command/<name>"
                )
        when = item.get("when", "before")
        if when not in GATE_PHASES:
            raise WorkflowError(f"gate '{name}' 'when' must be one of: {', '.join(GATE_PHASES)}")
        on_fail = item.get("on_fail", "block")
        if on_fail not in GATE_FAIL_ACTIONS:
            raise WorkflowError(f"gate '{name}' 'on_fail' must be one of: {', '.join(GATE_FAIL_ACTIONS)}")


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
