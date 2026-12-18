"""Guided domain-expert interview to generate a validated blueprint.yaml."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Callable

import yaml

from ..core.constants import (
    BLUEPRINT_FILE,
    GENERATOR_NAMES,
    NAME_PATTERN,
    WORKFLOW_HARNESS_NAMES,
)
from ..core.errors import WorkflowError
from ..core.harnesses import normalize_harness_name
from ..core.process import run_agent
from ..core.terminal import (
    ask,
    hint_text,
    resolve_color,
    section_header,
    warning_header,
)
from ..plan.validation import validate_blueprint
from .blueprint_view import format_blueprint
from .prompts import build_sop_blueprint_prompt
from .sop_ingest import check_multimodal_support, ingest_sop_files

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


_ask = ask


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
        colored = resolve_color(output_fn, None)
        output_fn(section_header("Workflow Interview", enabled=colored))
        output_fn(
            hint_text(
                "Answer in plain language. Press Enter to accept a [default].",
                enabled=colored,
            )
        )

    resolved_goal = (goal or "").strip()
    if not resolved_goal:
        resolved_goal = _ask(
            "What workflow do you want to automate, and who triggers it?",
            label="[1/7] Workflow Goal",
            required=True,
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
                "What short name should this workflow use?",
                suggested_name,
                label="[2/7] Workflow Name",
                hint="Format: kebab-case (e.g. refund-triage)",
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
            "What are the main steps?",
            "Review input, check requirements, summarize outcome",
            label="[3/7] Main Steps",
            hint="Describe the flow: inputs -> decisions -> outputs",
            input_fn=input_fn,
            output_fn=output_fn,
        )

    resolved_rules = (rules or "").strip()
    if not resolved_rules and interactive:
        resolved_rules = _ask(
            "Which rules must NEVER vary?",
            "None specified",
            label="[4/7] Fixed Rules",
            hint="Hard checks or eligibility rules that cannot be bent",
            input_fn=input_fn,
            output_fn=output_fn,
        )

    resolved_approvals = (approvals or "").strip()
    if not resolved_approvals and interactive:
        resolved_approvals = _ask(
            "Which actions require human approval before proceeding?",
            "Any irreversible or external action",
            label="[5/7] Human Approvals",
            hint="Checkpoints where a person must sign off",
            input_fn=input_fn,
            output_fn=output_fn,
        )

    raw_generator = generator
    if not raw_generator:
        raw_generator = (
            _ask(
                "Which generator CLI should build the blueprint?",
                "claude-code",
                label="[6/7] Generator CLI",
                hint=f"Options: {', '.join(GENERATOR_NAMES)}",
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
            "Which target harnesses should this workflow sync to?",
            (
                resolved_generator
                if resolved_generator in WORKFLOW_HARNESS_NAMES
                else "claude-code"
            ),
            label="[7/7] Target Harnesses",
            hint=f"Options (comma-separated): {', '.join(WORKFLOW_HARNESS_NAMES)}",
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

    colored = resolve_color(output_fn, None)
    open_questions = list(sop.get("open_questions") or [])
    if open_questions:
        if approve:
            raise WorkflowError(
                "blueprint has unresolved open_questions; resolve them interactively before approving: "
                + "; ".join(open_questions)
            )
        clarifications = list(sop.get("clarifications") or [])
        remaining = []
        total = len(open_questions)
        output_fn("")
        output_fn(
            warning_header(
                f"Clarifications needed before blueprint approval ({total}):",
                enabled=colored,
            )
        )
        for idx, question in enumerate(open_questions, start=1):
            answer = _ask(
                question,
                label=f"[{idx}/{total}] Clarification",
                hint="Leave blank to skip for now",
                input_fn=input_fn,
                output_fn=output_fn,
            )
            if answer:
                clarifications.append({"question": question, "answer": answer})
            else:
                remaining.append(question)
        sop["open_questions"] = remaining
        if clarifications:
            sop["clarifications"] = clarifications
        if remaining:
            sop["blueprint_approved"] = False
            return plan

    output_fn("")
    output_fn(format_blueprint(plan, use_color=colored))
    if approve:
        sop["blueprint_approved"] = True
        return plan

    decision = _ask(
        "Approve this blueprint for backend generation?",
        "accept",
        label="[Review] Blueprint Approval",
        hint="Options: accept, reject",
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
    plan_file: str = BLUEPRINT_FILE,
    input_fn: Callable[[str], str] = input,
    output_fn: Callable[[str], None] = print,
) -> Path | None:
    """Generate and validate blueprint.yaml from interview answers."""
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

    validate_blueprint(plan)

    if isinstance(plan.get("sop"), dict) and (approve or interactive_review):
        review_blueprint(
            plan, input_fn=input_fn, output_fn=output_fn, approve=approve, target=target
        )
        validate_blueprint(plan)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(
        yaml.safe_dump(plan, sort_keys=False, allow_unicode=True), encoding="utf-8"
    )
    return dest
