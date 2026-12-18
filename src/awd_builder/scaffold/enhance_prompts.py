"""Prompt builders for unified multi-layer workflow enhancement."""

from __future__ import annotations

import yaml


def build_enhance_classify_prompt(
    request_text: str,
    *,
    has_blueprint: bool,
    plan_summary: str,
    canonical_paths: list[str],
) -> str:
    """Build a prompt that classifies an enhancement request into process, plan, or component scope."""
    paths_block = "\n".join(f"  - {p}" for p in canonical_paths) if canonical_paths else "  (none)"
    blueprint_note = (
        "blueprint.yaml exists in this project."
        if has_blueprint
        else "blueprint.yaml does NOT exist in this project; do not return 'process' unless the user explicitly asks to create an SOP blueprint."
    )
    return (
        "Classify the workflow enhancement request below into exactly one scope and return ONLY valid YAML.\n\n"
        "Scopes:\n"
        "- process: Adds, removes, or changes business process steps, SOP rules, actors, or human approvals.\n"
        "- plan: Adds, removes, or rewires agents, skills, commands, scripts, or gates in workflow-plan.yaml without changing the underlying SOP.\n"
        "- component: Modifies instructions, prompts, script code, or gate settings in one or more existing canonical files.\n\n"
        f"Project state:\n- {blueprint_note}\n"
        f"- Existing workflow-plan.yaml summary:\n{plan_summary}\n"
        f"- Existing canonical files:\n{paths_block}\n\n"
        f"Enhancement request:\n{request_text.strip()}\n\n"
        "Return ONLY a YAML mapping with these keys:\n"
        "scope: process | plan | component\n"
        "rationale: <one short sentence>\n"
        "target_files: []  # when scope is component, list exact relative canonical paths from the list above\n"
    )


def build_blueprint_enhance_prompt(
    current_blueprint_yaml: str,
    request_text: str,
    ingested_sops: dict | None = None,
) -> str:
    """Build a prompt to incrementally update blueprint.yaml for a process-level enhancement."""
    sop_block = ""
    if ingested_sops:
        text = ingested_sops.get("extracted_text")
        if text:
            sop_block = "\nUpdated SOP source excerpts:\n" + text + "\n"

    return (
        "Incrementally update the existing SOP blueprint.yaml according to the enhancement request below.\n"
        "NON-DESTRUCTIVE RULES:\n"
        "- Preserve all unaffected steps, step IDs, actors, rules, approvals, name, generator, harnesses, and model.\n"
        "- Only add, modify, or remove the specific SOP steps, rules, actors, or approvals requested.\n"
        "- Keep sop.sources intact (or include any new sources) and do not invent unrelated changes.\n"
        "- Return ONLY the complete updated blueprint.yaml content as valid YAML (no markdown prose outside YAML).\n"
        "- Do not ask for confirmation, summarize a plan, or include prose before or after the YAML.\n\n"
        f"Enhancement request:\n{request_text.strip()}\n"
        f"{sop_block}\n"
        f"Current blueprint.yaml:\n```yaml\n{current_blueprint_yaml.rstrip()}\n```\n"
    )


def build_workflow_plan_incremental_prompt(
    current_plan_yaml: str,
    blueprint_diff: str,
    updated_blueprint: dict,
) -> str:
    """Build a prompt to incrementally patch workflow-plan.yaml from a blueprint diff."""
    bp_yaml = yaml.safe_dump(updated_blueprint, sort_keys=False, allow_unicode=True)
    return (
        "Incrementally update the existing workflow-plan.yaml to reflect the blueprint.yaml changes below.\n"
        "NON-DESTRUCTIVE RULES:\n"
        "- Preserve ALL existing unaffected agents, skills, commands, scripts, gates, folders, external_skills, "
        "sync, evals, harnesses, generator, and model.\n"
        "- Only add, modify, or remove the specific components, scripts, or gates directly impacted by the blueprint diff.\n"
        "- Keep existing component names and sop_steps references consistent for unaffected items.\n"
        "- Return ONLY the complete updated workflow-plan.yaml content as valid YAML.\n"
        "- Do not ask for confirmation, summarize a plan, or include prose before or after the YAML.\n\n"
        f"Blueprint diff:\n```diff\n{blueprint_diff.strip()}\n```\n\n"
        f"Updated blueprint.yaml:\n```yaml\n{bp_yaml.rstrip()}\n```\n\n"
        f"Current workflow-plan.yaml:\n```yaml\n{current_plan_yaml.rstrip()}\n```\n"
    )


def build_plan_enhance_prompt(
    current_plan_yaml: str,
    request_text: str,
    blueprint_yaml: str | None = None,
) -> str:
    """Build a prompt to incrementally update workflow-plan.yaml for a plan-level enhancement."""
    bp_section = (
        f"\nReference blueprint.yaml (read-only context):\n```yaml\n{blueprint_yaml.rstrip()}\n```\n"
        if blueprint_yaml
        else ""
    )
    return (
        "Incrementally update workflow-plan.yaml according to the enhancement request below.\n"
        "NON-DESTRUCTIVE RULES:\n"
        "- Preserve all unaffected agents, skills, commands, scripts, gates, harnesses, generator, model, sync, evals, "
        "external_skills, and folders.\n"
        "- Only add, update, or remove the specific agents, skills, commands, scripts, or gates requested.\n"
        "- Return ONLY the complete updated workflow-plan.yaml content as valid YAML.\n"
        "- Do not ask for confirmation, summarize a plan, or include prose before or after the YAML.\n\n"
        f"Enhancement request:\n{request_text.strip()}\n"
        f"{bp_section}\n"
        f"Current workflow-plan.yaml:\n```yaml\n{current_plan_yaml.rstrip()}\n```\n"
    )


def build_canonical_patch_prompt(
    rel_path: str,
    current_content: str,
    old_item: dict | None,
    new_item: dict,
) -> str:
    """Build a prompt to patch an existing canonical file in-place when its plan definition changed."""
    old_yaml = yaml.safe_dump(old_item, sort_keys=False, allow_unicode=True) if old_item else "(none)"
    new_yaml = yaml.safe_dump(new_item, sort_keys=False, allow_unicode=True)
    return (
        f"Patch the existing canonical file `{rel_path}` in-place to match its updated plan definition.\n"
        "NON-DESTRUCTIVE RULES:\n"
        "- Edit ONLY this file. Do not create, modify, or delete any other file.\n"
        "- Preserve existing structure, formatting, frontmatter keys, and unaffected sections.\n"
        "- Apply only the changes needed to align the file with the updated definition.\n\n"
        f"Previous definition:\n```yaml\n{old_yaml.rstrip()}\n```\n\n"
        f"Updated definition:\n```yaml\n{new_yaml.rstrip()}\n```\n\n"
        f"Current file content (`{rel_path}`):\n```\n{current_content.rstrip()}\n```\n"
    )
