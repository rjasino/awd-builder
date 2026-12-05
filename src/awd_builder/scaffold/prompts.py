"""Prompt construction and output formatting for workflow scaffolding."""

from ..core.constants import (
    CANONICAL_AGENTS,
    CANONICAL_COMMANDS,
    CANONICAL_SKILLS,
    MEMORY_SKILL_NAME,
)

AGENT_FORMAT_HINTS = {
    "canonical": (
        "Use the awd-builder canonical Markdown format: YAML frontmatter with `name` and `description`, "
        "followed by the system prompt as the Markdown body. The sync step creates each selected harness's native format."
    ),
}
MEMORY_AGENT_POLICY = f"""\
This workflow has private, consent-based memory. Before relevant work, consult the `{MEMORY_SKILL_NAME}` skill and recall only memories relevant to the current request. When a meaningful, potentially reusable preference, decision, convention, or fact is discovered or discussed, ask the user whether it should be saved. Never save anything without explicit approval. Follow the memory skill for every memory operation; do not silently edit the memory store or store credentials/secrets.
"""


def item_path(kind, name, tool):
    """Return the canonical relative file path for a workflow component."""
    if kind == "agent":
        return f"{CANONICAL_AGENTS.as_posix()}/{name}.md"
    if kind == "skill":
        return f"{CANONICAL_SKILLS.as_posix()}/{name}/SKILL.md"
    return f"{CANONICAL_COMMANDS.as_posix()}/{name}.md"


def build_prompt(kind, item, tool_name=None, agent_model=None):
    """Build the generator prompt and target relative path for a workflow component."""
    name = str(item["name"])
    description = str(item["description"]).strip()
    instructions = str(item.get("instructions") or "").strip() or "(none given; derive the details from the description)"
    rel_path = item_path(kind, name, None)
    rules = (
        f"Write exactly one file: {rel_path}\n"
        "Create parent folders as needed. Do not create or change any other file.\n"
        "Work non-interactively: all details are provided above, so do not ask questions. "
        "Make reasonable choices yourself."
    )

    if kind == "agent":
        model_hint = f' Set its `model` frontmatter field to exactly "{agent_model}".' if agent_model else ""
        body = (
            f'Using the skill-creator skill\'s guidance on writing clear, well-scoped instructions, '
            f'create one reusable agent named "{name}".\n\n'
            f"{AGENT_FORMAT_HINTS['canonical']}{model_hint}\n\n"
            "Tell the agent to consult the `workflow-memory` skill when relevant. "
            f"Include this mandatory memory policy in the agent's system prompt:\n{MEMORY_AGENT_POLICY}\n"
        )
    elif kind == "skill":
        body = (
            f'Use the skill-creator skill to create one new skill named "{name}".\n'
            "Skip its interview and its eval, benchmark, and description-optimization loops.\n\n"
        )
    else:
        body = (
            f'Use the command-creator skill to create one canonical workflow command named "/{name}". '
            "Skip its interactive questions and pattern selection, and go straight to writing the file. "
            "Put `name` and `description` in YAML frontmatter and use $ARGUMENTS for any arguments the user passes.\n\n"
        )

    return (
        f"{body}"
        f"Description: {description}\n\n"
        f"Instructions:\n{instructions}\n\n"
        f"{rules}"
    ), rel_path


def print_step(title):
    """Print a formatted step header to stdout."""
    print(f"\n== {title}")


def build_sop_blueprint_prompt(answers):
    """Build a domain-agnostic prompt that converts an SOP brief into a reviewable blueprint."""
    model_line = f"model: {answers['model']}\n" if answers.get("model") else ""
    harnesses_yaml = "\n".join(f"  - {h}" for h in answers["harnesses"])
    binary_refs = answers.get("sop_binary_refs") or []
    binary_section = ""
    if binary_refs:
        refs_lines = "\n".join(f"- {ref['path']} ({ref['kind']})" for ref in binary_refs)
        binary_section = (
            "\nAdditional visual/binary SOP files to inspect in the workspace:\n"
            f"{refs_lines}\n"
        )
    return (
        "Analyze the following Standard Operating Procedure (SOP) and propose a readable `workflow-plan.yaml` "
        "blueprint.\n"
        "Output ONLY valid YAML (no prose before or after, no markdown fences).\n\n"
        "SOP brief:\n"
        f"- Workflow name: {answers['name']}\n"
        f"- Process & trigger: {answers['goal']}\n"
        f"- Main steps: {answers['steps']}\n"
        f"- Fixed rules: {answers['rules']}\n"
        f"- Human approval checkpoints: {answers['approvals']}\n"
        f"{binary_section}\n"
        "Strict SOP-first rules:\n"
        "- Remain domain-agnostic; do not assume software engineering unless the SOP is about software.\n"
        "- You MUST NOT invent policy, thresholds, approval authority, or evidence requirements.\n"
        "- Put any missing, conflicting, or ambiguous policy questions into `sop.open_questions`.\n"
        "- Set `sop.blueprint_approved: false` so the domain expert reviews the blueprint first.\n"
        "- Map each SOP step to only the workflow pieces it actually needs (`commands`, `agents`, `skills`, "
        "`scripts`, `gates`, `evals`). Set `agent_required: false` for purely deterministic or human-only steps.\n"
        "- Include a short `rationale` on each step explaining why the proposed pieces fit the SOP need.\n"
        "- Link every generated component, script, and gate back to its source step ID(s) via `sop_steps`.\n"
        "- Every entry in top-level `agents`, `skills`, `commands`, and `scripts` MUST be a mapping with "
        "`name` (kebab-case, unique across `agents`/`skills`/`commands`) and a non-empty `description` "
        "(unlike `sop.steps[].mapping`, which lists only name strings). Define every name referenced in `mapping`.\n\n"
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
        "      inputs: [<input>]\n"
        "      outputs: [<output>]\n"
        "      rules: [<invariant rule>]\n"
        "      exceptions: [<exception or missing-info path>]\n"
        "      approvals: [<human checkpoint>]\n"
        "      agent_required: true\n"
        "      mapping:\n"
        "        agents: [<agent-name>]\n"
        "        skills: [<skill-name>]\n"
        "        commands: [<command-name>]\n"
        "        scripts: [<script-name>]\n"
        "        gates: [<gate-name>]\n"
        "      rationale: <short reason for the mapping>\n"
        "agents:\n"
        "  - name: <kebab-case>\n"
        "    description: <when to route to this agent>\n"
        "    instructions: |\n"
        "      <clear step-by-step instructions>\n"
        "    sop_steps: [<kebab-case-step-id>]\n"
        "skills:\n"
        "  - name: <kebab-case>\n"
        "    description: <specific trigger description>\n"
        "    instructions: |\n"
        "      <reusable checklist or procedure>\n"
        "    sop_steps: [<kebab-case-step-id>]\n"
        "commands:\n"
        "  - name: <kebab-case>\n"
        "    description: <short command description>\n"
        "    instructions: |\n"
        "      <command instructions using $ARGUMENTS>\n"
        "    sop_steps: [<kebab-case-step-id>]\n"
        "scripts:\n"
        "  - name: <kebab-case>\n"
        "    description: <what deterministic check this script performs>\n"
        "    runtime: python\n"
        "    sop_steps: [<kebab-case-step-id>]\n"
        "gates:\n"
        "  - name: <kebab-case>\n"
        "    kind: approval\n"
        "    applies_to: [agent/<agent-name>]\n"
        "    sop_steps: [<kebab-case-step-id>]\n"
    )


def build_blueprint_update_prompt(current_yaml, ingested):
    """Build a prompt to reconcile an existing Layer 2 blueprint with updated Layer 1 SOP sources."""
    binary_refs = ingested.get("binary_refs") or []
    binary_section = ""
    if binary_refs:
        refs_lines = "\n".join(f"- {ref['path']} ({ref['kind']})" for ref in binary_refs)
        binary_section = f"\nVisual/binary SOP files to inspect:\n{refs_lines}\n"
    return (
        "Update the existing Layer 2 workflow blueprint YAML to reflect the current Layer 1 SOP sources.\n"
        "Output ONLY valid YAML (no prose before or after, no markdown fences).\n\n"
        "Reconciliation rules:\n"
        "- Preserve existing `sop.steps[].id` values, `sop_steps` links, and manual component customizations "
        "where still valid.\n"
        "- Do NOT invent policy, thresholds, or approval authority; put new gaps into `sop.open_questions`.\n"
        "- Set `sop.blueprint_approved: false` so the author can review the proposed diff.\n\n"
        f"Current blueprint YAML:\n{current_yaml}\n\n"
        f"Updated SOP text:\n{ingested.get('extracted_text') or '(see attached binary/image SOP files)'}\n"
        f"{binary_section}"
    )
