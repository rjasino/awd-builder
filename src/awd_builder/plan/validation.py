"""Validation rules for workflow-plan.yaml."""

from __future__ import annotations

import re
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

from ..core.constants import (
    ANTIGRAVITY_AGENT_MODELS,
    DEFAULT_SCRIPT_RUNTIME,
    EVAL_ROUTE_PATTERN,
    GATE_FAIL_ACTIONS,
    GATE_KINDS,
    GATE_PHASES,
    GENERATOR_NAMES,
    ITEM_KINDS,
    NAME_PATTERN,
    ONBOARDING_FIELD_TYPES,
    OPENCODE_MODEL_PATTERN,
    SCRIPT_RUNTIMES,
    SOP_SOURCE_KINDS,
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
from .model import resolve_generator_model

_BLUEPRINT_FORBIDDEN_KEYS = ("agents", "skills", "commands", "scripts", "gates")


def _validate_metadata(plan: dict[str, Any]) -> tuple[list[str], str]:
    """Validate common workflow metadata and return (harnesses, generator)."""
    if not isinstance(plan, dict):
        raise WorkflowError("the plan must be a YAML mapping")
    if not plan.get("name"):
        raise WorkflowError("the plan needs a 'name'")
    harnesses = workflow_harnesses(plan)
    if not harnesses:
        raise WorkflowError(f"'harnesses' must contain at least one of: {', '.join(WORKFLOW_HARNESS_NAMES)}")
    generator = workflow_generator(plan)
    if generator not in GENERATOR_NAMES:
        raise WorkflowError(f"'generator' must be one of: {', '.join(GENERATOR_NAMES)}")
    default_harness = plan.get("default_harness")
    if default_harness is not None:
        normalized_default = normalize_harness_name(default_harness)
        if not isinstance(default_harness, str) or normalized_default not in harnesses:
            raise WorkflowError(f"'default_harness' must be one of the plan's harnesses: {', '.join(harnesses)}")
    gen_model = resolve_generator_model(plan)
    if gen_model is not None:
        field_name = "'generator_model'" if plan.get("generator_model") is not None else "'model'"
        if generator == "opencode":
            check_opencode_model(gen_model, field_name)
        else:
            check_model(gen_model, field_name)
    return harnesses, generator


def validate_blueprint(blueprint: dict[str, Any]) -> None:
    """Validate a parsed SOP blueprint (blueprint.yaml), forbidding component definitions."""
    _validate_metadata(blueprint)
    for key in _BLUEPRINT_FORBIDDEN_KEYS:
        if key in blueprint:
            raise WorkflowError(
                f"blueprint.yaml must not contain '{key}'; component definitions belong in workflow-plan.yaml"
            )
    if blueprint.get("sop") is None:
        raise WorkflowError("blueprint.yaml requires an 'sop' mapping")
    check_sop(blueprint["sop"], allow_mapping=False)


def validate_plan(plan):
    """Validate a parsed workflow plan dictionary, raising WorkflowError on invalid fields."""
    harnesses, _ = _validate_metadata(plan)
    if plan.get("blueprint") is not None:
        check_safe_relative_file(plan["blueprint"], "blueprint")
    workflow_eval_exclusions(plan)
    workflow_sync_exclusions(plan)
    workflow_external_skills(plan)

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
                        f"{where} must be one of: {', '.join(ANTIGRAVITY_AGENT_MODELS)} when targeting Antigravity"
                    )

    script_runtime = plan.get("script_runtime")
    if "script_runtime" in plan and script_runtime not in SCRIPT_RUNTIMES:
        raise WorkflowError(f"'script_runtime' must be one of: {', '.join(SCRIPT_RUNTIMES)}")
    script_names = check_scripts(plan.get("scripts"))
    check_gates(plan.get("gates"), script_names)
    sop_step_ids = check_sop(plan.get("sop"))
    check_sop_steps_refs(plan, sop_step_ids)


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
        runtime = item.get("runtime", DEFAULT_SCRIPT_RUNTIME)
        if runtime not in SCRIPT_RUNTIMES:
            raise WorkflowError(f"script '{name}' runtime must be one of: {', '.join(SCRIPT_RUNTIMES)}")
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
            if script not in script_names:
                raise WorkflowError(f"gate '{name}' references unknown script '{script}'")
        applies_to = item.get("applies_to")
        if not isinstance(applies_to, list) or not applies_to:
            raise WorkflowError(f"gate '{name}' must define a non-empty 'applies_to' route list")
        for route in applies_to:
            if not isinstance(route, str) or not EVAL_ROUTE_PATTERN.fullmatch(route):
                raise WorkflowError(
                    f"gate '{name}' applies_to route '{route}' must look like agent/<name>, skill/<name>, or command/<name>"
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


_SOP_MAPPING_KEYS = ("commands", "agents", "skills", "scripts", "gates", "evals")
_SOP_LIST_FIELDS = ("inputs", "decisions", "outputs", "rules", "exceptions", "approvals", "examples")
_SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")
_PROFILE_KEY_PATTERN = re.compile(r"^[a-z][a-z0-9_-]*$")


def check_sop_onboarding(onboarding: Any) -> None:
    """Validate optional 'sop.onboarding' metadata for structured user onboarding."""
    if onboarding is None:
        return
    if not isinstance(onboarding, dict):
        raise WorkflowError("'sop.onboarding' must be a mapping")
    required = onboarding.get("required", True)
    if not isinstance(required, bool):
        raise WorkflowError("'sop.onboarding.required' must be a boolean")
    schema_version = onboarding.get("schema_version", 1)
    if isinstance(schema_version, bool) or not isinstance(schema_version, int) or schema_version < 1:
        raise WorkflowError("'sop.onboarding.schema_version' must be a positive integer")
    for list_key in ("audience", "prerequisites", "checklist"):
        if onboarding.get(list_key) is not None:
            _check_string_list(onboarding[list_key], f"sop.onboarding.{list_key}")
    fields = onboarding.get("profile_fields")
    if fields is None:
        return
    if not isinstance(fields, list):
        raise WorkflowError("'sop.onboarding.profile_fields' must be a list")
    seen_keys: set[str] = set()
    for idx, field in enumerate(fields):
        prefix = f"sop.onboarding.profile_fields[{idx}]"
        if not isinstance(field, dict):
            raise WorkflowError(f"{prefix} must be a mapping")
        key = field.get("key")
        if not isinstance(key, str) or not _PROFILE_KEY_PATTERN.fullmatch(key):
            raise WorkflowError(
                f"{prefix}.key '{key}' must start with a letter and use lowercase letters, digits, '-' or '_'"
            )
        if key in seen_keys:
            raise WorkflowError(f"duplicate onboarding profile_field key '{key}'")
        seen_keys.add(key)
        label = field.get("label")
        if not isinstance(label, str) or not label.strip():
            raise WorkflowError(f"{prefix}.label must be a non-empty string")
        field_type = field.get("type", "string")
        if field_type not in ONBOARDING_FIELD_TYPES:
            raise WorkflowError(f"{prefix}.type must be one of: {', '.join(ONBOARDING_FIELD_TYPES)}")
        field_required = field.get("required", True)
        if not isinstance(field_required, bool):
            raise WorkflowError(f"{prefix}.required must be a boolean")
        desc = field.get("description")
        if desc is not None and (not isinstance(desc, str) or not desc.strip()):
            raise WorkflowError(f"{prefix}.description must be a non-empty string")
        if field_type == "choice":
            choices = field.get("choices")
            if not isinstance(choices, list) or not choices:
                raise WorkflowError(f"{prefix}.choices must be a non-empty list when type is 'choice'")
            _check_string_list(choices, f"{prefix}.choices")


def check_sop_sources(sources: Any) -> None:
    """Validate optional 'sop.sources' entries (path, sha256, kind)."""
    if sources is None:
        return
    if not isinstance(sources, list):
        raise WorkflowError("'sop.sources' must be a list")
    for entry in sources:
        if not isinstance(entry, dict):
            raise WorkflowError("every entry in 'sop.sources' must be a mapping")
        check_safe_relative_file(entry.get("path"), "sop.sources[].path")
        sha = entry.get("sha256")
        if not isinstance(sha, str) or not _SHA256_PATTERN.fullmatch(sha):
            raise WorkflowError(f"sop source '{entry.get('path')}' must have a 64-char lowercase hex 'sha256'")
        kind = entry.get("kind")
        if kind not in SOP_SOURCE_KINDS:
            raise WorkflowError(f"sop source '{entry.get('path')}' kind must be one of: {', '.join(SOP_SOURCE_KINDS)}")


def check_safe_relative_file(value: Any, field: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise WorkflowError(f"'{field}' must be a non-empty relative file path")
    portable = value.replace("\\", "/")
    posix_path = PurePosixPath(portable)
    win_path = PureWindowsPath(value)
    path = Path(portable)
    if path.is_absolute() or posix_path.is_absolute() or win_path.is_absolute() or win_path.drive or ".." in path.parts:
        raise WorkflowError(f"'{field}' ('{value}') must be a safe relative path inside the project")


def _check_string_list(value: Any, field: str) -> None:
    if not isinstance(value, list) or not all(isinstance(v, str) and v.strip() for v in value):
        raise WorkflowError(f"'{field}' must be a list of non-empty strings")


def check_sop_clarifications(clarifications: Any) -> None:
    """Validate optional 'sop.clarifications' entries as {question, answer} mappings."""
    if clarifications is None:
        return
    if not isinstance(clarifications, list):
        raise WorkflowError("'sop.clarifications' must be a list")
    for idx, entry in enumerate(clarifications):
        if not isinstance(entry, dict):
            raise WorkflowError(f"sop.clarifications[{idx}] must be a mapping")
        for key in ("question", "answer"):
            val = entry.get(key)
            if not isinstance(val, str) or not val.strip():
                raise WorkflowError(f"sop.clarifications[{idx}].{key} must be a non-empty string")


def check_sop(sop: dict[str, Any] | None, *, allow_mapping: bool = True) -> set[str]:
    """Validate the 'sop' section of blueprint.yaml (or legacy workflow-plan.yaml) and return step IDs."""
    if sop is None:
        return set()
    if not isinstance(sop, dict):
        raise WorkflowError("'sop' must be a mapping")
    for required in ("summary", "trigger"):
        val = sop.get(required)
        if not isinstance(val, str) or not val.strip():
            raise WorkflowError(f"'sop.{required}' must be a non-empty string")
    if sop.get("actors") is not None:
        _check_string_list(sop["actors"], "sop.actors")
    if sop.get("source_file") is not None:
        check_safe_relative_file(sop["source_file"], "sop.source_file")
    check_sop_sources(sop.get("sources"))
    check_sop_clarifications(sop.get("clarifications"))
    check_sop_onboarding(sop.get("onboarding"))
    open_questions = sop.get("open_questions") or []
    if open_questions:
        _check_string_list(open_questions, "sop.open_questions")
    blueprint_approved = sop.get("blueprint_approved", False)
    if not isinstance(blueprint_approved, bool):
        raise WorkflowError("'sop.blueprint_approved' must be a boolean")
    if blueprint_approved and open_questions:
        raise WorkflowError("'sop.blueprint_approved' cannot be true while 'sop.open_questions' is non-empty")

    steps = sop.get("steps")
    if not isinstance(steps, list) or not steps:
        raise WorkflowError("'sop.steps' must be a non-empty list")

    step_ids: set[str] = set()
    for step in steps:
        if not isinstance(step, dict):
            raise WorkflowError("every entry in 'sop.steps' must be a mapping")
        step_id = step.get("id")
        if not isinstance(step_id, str) or not NAME_PATTERN.fullmatch(step_id):
            raise WorkflowError(f"SOP step id '{step_id}' must be kebab-case, for example verify-eligibility")
        if step_id in step_ids:
            raise WorkflowError(f"duplicate SOP step id '{step_id}'")
        step_ids.add(step_id)
        for req in ("title", "responsibility"):
            val = step.get(req)
            if not isinstance(val, str) or not val.strip():
                raise WorkflowError(f"SOP step '{step_id}' needs a non-empty '{req}'")
        if step.get("agent_required") is not None and not isinstance(step["agent_required"], bool):
            raise WorkflowError(f"SOP step '{step_id}' 'agent_required' must be a boolean")
        for list_field in _SOP_LIST_FIELDS:
            if step.get(list_field) is not None:
                _check_string_list(step[list_field], f"sop.steps[{step_id}].{list_field}")
        if step.get("rationale") is not None and not isinstance(step["rationale"], str):
            raise WorkflowError(f"SOP step '{step_id}' 'rationale' must be a string")
        mapping = step.get("mapping")
        if mapping is not None:
            if not allow_mapping:
                raise WorkflowError(
                    f"SOP step '{step_id}' must not include 'mapping' in blueprint.yaml; "
                    "component mappings belong in workflow-plan.yaml"
                )
            if not isinstance(mapping, dict):
                raise WorkflowError(f"SOP step '{step_id}' 'mapping' must be a mapping")
            unsupported = sorted(set(mapping) - set(_SOP_MAPPING_KEYS))
            if unsupported:
                raise WorkflowError(f"SOP step '{step_id}' mapping has unsupported key(s): {', '.join(unsupported)}")
            for key, names in mapping.items():
                if names is not None:
                    _check_string_list(names, f"sop.steps[{step_id}].mapping.{key}")
    return step_ids


def check_sop_steps_refs(plan: dict[str, Any], sop_step_ids: set[str]) -> None:
    """Validate optional 'sop_steps' provenance lists on components, scripts, and gates."""
    for section in (*ITEM_KINDS, "scripts", "gates"):
        for item in plan.get(section) or []:
            if not isinstance(item, dict) or "sop_steps" not in item or item["sop_steps"] is None:
                continue
            name = item.get("name", "<unnamed>")
            refs = item["sop_steps"]
            _check_string_list(refs, f"{section}[{name}].sop_steps")
            if sop_step_ids:
                unknown = [ref for ref in refs if ref not in sop_step_ids]
                if unknown:
                    raise WorkflowError(f"{section} '{name}' references unknown sop_steps: {', '.join(unknown)}")
