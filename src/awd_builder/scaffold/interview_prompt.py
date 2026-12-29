"""Prompt construction and output parsing for the workflow interview."""

from __future__ import annotations

import re
from typing import Any


def build_interview_prompt(answers: dict[str, Any]) -> str:
    """Build the generator prompt that turns interview answers into blueprint.yaml."""
    model_line = f"model: {answers['model']}\n" if answers.get("model") else ""
    harnesses_yaml = "\n".join(f"  - {h}" for h in answers["harnesses"])
    return (
        "Design a domain-appropriate `blueprint.yaml` SOP blueprint from this user interview.\n"
        "Output ONLY valid YAML (no prose before or after, no markdown fences).\n\n"
        "Interview summary:\n"
        f"- Workflow name: {answers['name']}\n"
        f"- Goal & trigger: {answers['goal']}\n"
        f"- Main steps: {answers['steps']}\n"
        f"- Fixed rules that must never vary: {answers['rules']}\n"
        f"- Human approval checkpoints: {answers['approvals']}\n\n"
        "Design principles:\n"
        "- Remain domain-agnostic; avoid software jargon unless the goal is software.\n"
        "- Capture process steps, fixed rules, approvals, and open questions under `sop:`.\n"
        "- Do NOT include `agents`, `skills`, `commands`, `scripts`, or `gates` in `blueprint.yaml`.\n\n"
        "Required top-level YAML structure:\n"
        f"name: {answers['name']}\n"
        f"generator: {answers['generator']}\n"
        "harnesses:\n"
        f"{harnesses_yaml}\n"
        f"{model_line}"
        "sop:\n"
        "  summary: <plain-language summary>\n"
        "  trigger: <who or what starts the process>\n"
        "  actors: [<domain role>]\n"
        "  blueprint_approved: false\n"
        "  open_questions: [<targeted clarification question if policy is missing>]\n"
        "  onboarding:\n"
        "    required: true\n"
        "    schema_version: 1\n"
        "    audience: [<who uses this workflow>]\n"
        "    prerequisites: [<tools, access, or files needed before starting>]\n"
        "    checklist: [<domain rule or step user must acknowledge>]\n"
        "    profile_fields:\n"
        "      - key: <snake_or_kebab_key>\n"
        "        label: <human label>\n"
        "        type: string\n"
        "        required: true\n"
        "        description: <why the workflow needs this context>\n"
        "  steps:\n"
        "    - id: <kebab-case-step-id>\n"
        "      title: <readable step title>\n"
        "      responsibility: <what this step does>\n"
        "      rules: [<invariant rule>]\n"
        "      approvals: [<human checkpoint>]\n"
        "      agent_required: true\n"
    )


def extract_yaml_text(raw_text: str) -> str:
    """Extract YAML text from model output, stripping optional code fences and prose."""
    text = raw_text.strip()
    for pattern in (
        r"^```(?:ya?ml)?\s*\n(.*?)\n```\s*$",
        r"```ya?ml\s*\n(.*?)\n```",
        r"```\s*\n(.*?)\n```",
    ):
        match = re.search(pattern, text, re.DOTALL | re.IGNORECASE)
        if match:
            return match.group(1).strip()
    return text
