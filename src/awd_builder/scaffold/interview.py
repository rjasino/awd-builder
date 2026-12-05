"""Guided domain-expert interview to generate a validated workflow-plan.yaml."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Callable

import yaml

from ..core.constants import (
    GENERATOR_NAMES,
    NAME_PATTERN,
    PLAN_FILE,
    WORKFLOW_HARNESS_NAMES,
)
from ..core.errors import WorkflowError
from ..core.harnesses import normalize_harness_name
from ..core.process import run_agent
from ..plan.validation import check_sop_sources, validate_plan
from .prompts import build_sop_blueprint_prompt
from .sop_ingest import (
    check_multimodal_support,
    ingest_sop_files,
    persist_clarifications,
)

INTERVIEW_TIMEOUT_SECONDS = 300


def _slugify(text, fallback="my-workflow"):
    """Convert free-form text into a valid kebab-case workflow name."""
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    slug = re.sub(r"-{2,}", "-", slug)
    if slug and NAME_PATTERN.match(slug):
        return slug[:48].rstrip("-") or fallback
    return fallback


def _parse_harnesses(raw):
    """Parse a comma-separated string or list of harness names."""
    items = [raw] if isinstance(raw, str) else list(raw or [])
    parts = []
    for item in items:
        for piece in str(item).split(","):
            cleaned = piece.strip()
            if cleaned:
                parts.append(normalize_harness_name(cleaned))
    if not parts:
        return ["claude-code"]
    invalid = [h for h in parts if h not in WORKFLOW_HARNESS_NAMES]
    if invalid:
        supported = ", ".join(WORKFLOW_HARNESS_NAMES)
        raise WorkflowError(
            f"unsupported harness(es): {', '.join(invalid)} (choose from: {supported})"
        )
    # Preserve order while deduplicating.
    return list(dict.fromkeys(parts))


def _ask(prompt_text, default="", *, input_fn=input, output_fn=print):
    """Prompt the user for a single line of input with an optional default."""
    suffix = f" [{default}]" if default else ""
    output_fn(f"{prompt_text}{suffix}: ")
    answer = input_fn("").strip()
    return answer if answer else default


def collect_interview_answers(
    *,
    name: str | None = None,
    goal: str | None = None,
    steps: str | None = None,
    rules: str | None = None,
    approvals: str | None = None,
    generator: str | None = None,
    harnesses: str | list[str] | None = None,
    model: str | None = None,
    sop_file: Path | str | None = None,
    sop_files: list[Path | str] | None = None,
    target: Path | str | None = None,
    default_name: str = "my-workflow",
    input_fn: Callable[[str], str] = input,
    output_fn: Callable[[str], None] = print,
) -> dict[str, Any]:
    """Collect workflow requirements interactively, from arguments, or from SOP files."""
    sop_inputs: list[Path | str] = []
    if sop_file is not None:
        sop_inputs.append(sop_file)
    if sop_files:
        sop_inputs.extend(sop_files)

    sop_source_file = None
    sop_sources: list[dict[str, str]] = []
    sop_binary_refs: list[dict[str, str]] = []
    if sop_inputs:
        ingested = ingest_sop_files(sop_inputs, target=target)
        sop_sources = ingested["sources"]
        sop_binary_refs = ingested["binary_refs"]
        sop_source_file = sop_sources[0]["path"]
        extracted = ingested["extracted_text"]
        if not goal:
            if extracted:
                goal = extracted
            else:
                goal = "Analyze the attached SOP document(s): " + ", ".join(
                    s["path"] for s in sop_sources
                )

    interactive = goal is None
    if interactive:
        output_fn(
            "Let's design your workflow. Answer in plain language; press Enter to accept defaults.\n"
        )

    resolved_goal = (goal or "").strip()
    if not resolved_goal:
        resolved_goal = _ask(
            "1. What workflow do you want to automate, and who triggers it?",
            input_fn=input_fn,
            output_fn=output_fn,
        )
    if not resolved_goal:
        raise WorkflowError("a workflow description/goal is required")

    suggested_name = _slugify(
        name or resolved_goal.split(".")[0], fallback=default_name
    )
    if name:
        resolved_name = _slugify(name, fallback=default_name)
    elif interactive:
        resolved_name = _slugify(
            _ask(
                "2. Workflow name (kebab-case)",
                suggested_name,
                input_fn=input_fn,
                output_fn=output_fn,
            ),
            fallback=suggested_name,
        )
    else:
        resolved_name = suggested_name

    resolved_steps = (steps or "").strip()
    if not resolved_steps and interactive:
        resolved_steps = _ask(
            "3. What are the main steps (inputs -> decisions -> outputs)?",
            "Review input, check requirements, summarize outcome",
            input_fn=input_fn,
            output_fn=output_fn,
        )

    resolved_rules = (rules or "").strip()
    if not resolved_rules and interactive:
        resolved_rules = _ask(
            "4. Which rules must NEVER vary (hard checks or eligibility rules)?",
            "None specified",
            input_fn=input_fn,
            output_fn=output_fn,
        )

    resolved_approvals = (approvals or "").strip()
    if not resolved_approvals and interactive:
        resolved_approvals = _ask(
            "5. Which actions require human approval before proceeding?",
            "Any irreversible or external action",
            input_fn=input_fn,
            output_fn=output_fn,
        )

    raw_generator = generator
    if not raw_generator:
        raw_generator = (
            _ask(
                f"6. Generator CLI ({', '.join(GENERATOR_NAMES)})",
                "claude-code",
                input_fn=input_fn,
                output_fn=output_fn,
            )
            if interactive
            else "claude-code"
        )
    resolved_generator = normalize_harness_name(raw_generator.strip())
    if resolved_generator not in GENERATOR_NAMES:
        raise WorkflowError(
            f"unsupported generator '{resolved_generator}' (choose from: {', '.join(GENERATOR_NAMES)})"
        )

    raw_harnesses = harnesses
    if raw_harnesses is None and interactive:
        raw_harnesses = _ask(
            f"7. Target harnesses, comma-separated ({', '.join(WORKFLOW_HARNESS_NAMES)})",
            (
                resolved_generator
                if resolved_generator in WORKFLOW_HARNESS_NAMES
                else "claude-code"
            ),
            input_fn=input_fn,
            output_fn=output_fn,
        )
    resolved_harnesses = _parse_harnesses(
        raw_harnesses if raw_harnesses is not None else [resolved_generator]
    )

    resolved_model = model.strip() if isinstance(model, str) and model.strip() else None

    return {
        "name": resolved_name,
        "goal": resolved_goal,
        "steps": resolved_steps
        or "Review input, check requirements, summarize outcome",
        "rules": resolved_rules or "None specified",
        "approvals": resolved_approvals or "Any irreversible or external action",
        "generator": resolved_generator,
        "harnesses": resolved_harnesses,
        "model": resolved_model,
        "sop_source_file": sop_source_file,
        "sop_sources": sop_sources,
        "sop_binary_refs": sop_binary_refs,
    }


def build_interview_prompt(answers: dict[str, Any]) -> str:
    """Build the generator prompt that turns interview answers into workflow-plan.yaml."""
    model_line = f"model: {answers['model']}\n" if answers.get("model") else ""
    harnesses_yaml = "\n".join(f"  - {h}" for h in answers["harnesses"])
    return (
        "Design a domain-appropriate `workflow-plan.yaml` from this user interview.\n"
        "Output ONLY valid YAML (no prose before or after, no markdown fences).\n\n"
        "Interview summary:\n"
        f"- Workflow name: {answers['name']}\n"
        f"- Goal & trigger: {answers['goal']}\n"
        f"- Main steps: {answers['steps']}\n"
        f"- Fixed rules that must never vary: {answers['rules']}\n"
        f"- Human approval checkpoints: {answers['approvals']}\n\n"
        "Design principles:\n"
        "- Tailor all folders, agents, skills, and commands to the user's actual domain (avoid software jargon unless the goal is software).\n"
        "- Separate judgment (agents/skills) from fixed rules and approvals (encode fixed rules and approval checkpoints explicitly in checklists and agent instructions).\n"
        "- Every component `name` must be kebab-case and unique across agents, skills, and commands.\n"
        "- Do NOT use reserved names `workflow-memory` or `memory`.\n"
        "- Include `$ARGUMENTS` in command `instructions` where user input is passed.\n\n"
        "Required top-level YAML structure:\n"
        f"name: {answers['name']}\n"
        f"generator: {answers['generator']}\n"
        "harnesses:\n"
        f"{harnesses_yaml}\n"
        f"{model_line}"
        "folders:\n"
        "  - docs\n"
        "  - inputs\n"
        "  - outputs\n"
        "agents:\n"
        "  - name: <kebab-case>\n"
        "    description: <when to route to this agent>\n"
        "    instructions: |\n"
        "      <clear step-by-step instructions>\n"
        "skills:\n"
        "  - name: <kebab-case>\n"
        "    description: <specific trigger description>\n"
        "    instructions: |\n"
        "      <reusable checklist or procedure>\n"
        "commands:\n"
        "  - name: <kebab-case>\n"
        "    description: <short command description>\n"
        "    instructions: |\n"
        "      <command instructions using $ARGUMENTS>\n"
    )


def extract_yaml_text(raw_text: str) -> str:
    """Extract YAML text from model output, stripping optional code fences."""
    text = raw_text.strip()
    fence_match = re.match(
        r"^```(?:ya?ml)?\s*\n(.*?)\n```\s*$", text, re.DOTALL | re.IGNORECASE
    )
    if fence_match:
        return fence_match.group(1).strip()
    return text


def format_blueprint(plan: dict[str, Any]) -> str:
    """Render a domain-readable summary of an SOP workflow blueprint."""
    sop = plan.get("sop") or {}
    lines = [
        f"Workflow Blueprint: {plan.get('name', 'unnamed')}",
        f"Summary: {sop.get('summary', '')}",
        f"Trigger: {sop.get('trigger', '')}",
    ]
    actors = sop.get("actors") or []
    if actors:
        lines.append(f"Actors: {', '.join(actors)}")
    open_questions = sop.get("open_questions") or []
    if open_questions:
        lines.append("Open Questions:")
        for idx, question in enumerate(open_questions, start=1):
            lines.append(f"  {idx}. {question}")
    lines.append("Steps:")
    for idx, step in enumerate(sop.get("steps") or [], start=1):
        lines.append(f"  {idx}. [{step['id']}] {step['title']}")
        lines.append(f"     Responsibility: {step['responsibility']}")
        if step.get("inputs"):
            lines.append(f"     Inputs: {', '.join(step['inputs'])}")
        if step.get("outputs"):
            lines.append(f"     Outputs: {', '.join(step['outputs'])}")
        if step.get("exceptions"):
            lines.append(f"     Exceptions: {'; '.join(step['exceptions'])}")
        if step.get("approvals"):
            lines.append(f"     Approvals: {'; '.join(step['approvals'])}")
        mapping = step.get("mapping") or {}
        pieces = [f"{k}={','.join(v)}" for k, v in mapping.items() if v]
        mode = "agent" if step.get("agent_required", True) else "agentless"
        lines.append(f"     Pieces ({mode}): {', '.join(pieces) if pieces else 'none'}")
        if step.get("rationale"):
            lines.append(f"     Rationale: {step['rationale']}")
    return "\n".join(lines)


def review_blueprint(
    plan: dict[str, Any],
    *,
    input_fn: Callable[[str], str] = input,
    output_fn: Callable[[str], None] = print,
    approve: bool = False,
    target: Path | str | None = None,
) -> dict[str, Any]:
    """Resolve open SOP questions and obtain explicit human approval of the blueprint."""
    sop = plan.get("sop")
    if not isinstance(sop, dict):
        return plan

    open_questions = list(sop.get("open_questions") or [])
    if open_questions:
        if approve:
            raise WorkflowError(
                "blueprint has unresolved open_questions; resolve them interactively before approving: "
                + "; ".join(open_questions)
            )
        clarifications = list(sop.get("clarifications") or [])
        remaining = []
        output_fn("Clarifications needed before blueprint approval:")
        for question in open_questions:
            answer = _ask(question, input_fn=input_fn, output_fn=output_fn)
            if answer:
                clarifications.append({"question": question, "answer": answer})
            else:
                remaining.append(question)
        sop["open_questions"] = remaining
        if clarifications:
            if (
                target is not None
                and isinstance(sop.get("sources"), list)
                and sop["sources"]
            ):
                check_sop_sources(sop["sources"])
                sop["sources"] = persist_clarifications(
                    target, sop["sources"], clarifications
                )
            else:
                existing_clar = list(sop.get("clarifications") or [])
                sop["clarifications"] = existing_clar + clarifications
        if remaining:
            sop["blueprint_approved"] = False
            return plan

    output_fn(format_blueprint(plan))
    if approve:
        sop["blueprint_approved"] = True
        return plan

    decision = _ask(
        "Approve this blueprint for backend generation? (accept/reject)",
        "accept",
        input_fn=input_fn,
        output_fn=output_fn,
    ).lower()
    sop["blueprint_approved"] = decision in {"y", "yes", "accept"}
    return plan


def run_interview(
    target: Path | str,
    *,
    answers: dict[str, Any],
    dry_run: bool = False,
    force: bool = False,
    approve: bool = False,
    interactive_review: bool = False,
    plan_file: str = PLAN_FILE,
    input_fn: Callable[[str], str] = input,
    output_fn: Callable[[str], None] = print,
) -> Path | None:
    """Generate and validate workflow-plan.yaml from interview answers."""
    target = Path(target)
    dest = target / plan_file
    if dest.exists() and not force and not dry_run:
        raise WorkflowError(f"{dest} already exists (use --force to overwrite)")

    prompt = (
        build_sop_blueprint_prompt(answers)
        if answers.get("sop_source_file") or answers.get("sop_sources")
        else build_interview_prompt(answers)
    )
    for warning in check_multimodal_support(
        answers["generator"], {"binary_refs": answers.get("sop_binary_refs") or []}
    ):
        output_fn(f"warning: {warning}")
    if dry_run:
        print("=== interview prompt ===")
        print(prompt)
        return None

    returncode, stdout, stderr = run_agent(
        answers["generator"],
        prompt,
        target,
        write=False,
        timeout=INTERVIEW_TIMEOUT_SECONDS,
        model=answers.get("model"),
    )
    if returncode != 0:
        detail = (stderr or stdout).strip()[-800:]
        raise WorkflowError(f"interview generation failed ({returncode}): {detail}")

    yaml_text = extract_yaml_text(stdout)
    try:
        plan = yaml.safe_load(yaml_text)
    except yaml.YAMLError as error:
        raise WorkflowError(f"generator returned invalid YAML: {error}") from error

    if not isinstance(plan, dict):
        raise WorkflowError("generator output must be a YAML mapping")

    # Ensure user-selected generator/harnesses/model are preserved.
    plan["name"] = plan.get("name") or answers["name"]
    plan["generator"] = answers["generator"]
    plan["harnesses"] = answers["harnesses"]
    if answers.get("model"):
        plan["model"] = answers["model"]

    sop_driven = bool(answers.get("sop_source_file") or answers.get("sop_sources"))
    if sop_driven and not isinstance(plan.get("sop"), dict):
        raise WorkflowError(
            "generator output for an SOP-driven interview must include an 'sop' mapping"
        )
    if isinstance(plan.get("sop"), dict):
        if answers.get("sop_source_file"):
            plan["sop"]["source_file"] = answers["sop_source_file"]
        if answers.get("sop_sources"):
            plan["sop"]["sources"] = answers["sop_sources"]
        if (approve or interactive_review) and plan["sop"].get("open_questions"):
            plan["sop"]["blueprint_approved"] = False

    validate_plan(plan)

    if isinstance(plan.get("sop"), dict) and (approve or interactive_review):
        review_blueprint(
            plan, input_fn=input_fn, output_fn=output_fn, approve=approve, target=target
        )
        validate_plan(plan)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(
        yaml.safe_dump(plan, sort_keys=False, allow_unicode=True), encoding="utf-8"
    )
    return dest
