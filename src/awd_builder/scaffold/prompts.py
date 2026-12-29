"""Prompt construction and output formatting for workflow scaffolding."""

from typing import Any

from ..core.constants import (
    CANONICAL_AGENTS,
    CANONICAL_COMMANDS,
    CANONICAL_SCRIPTS,
    CANONICAL_SKILLS,
    DEFAULT_SCRIPT_RUNTIME,
    MEMORY_SKILL_NAME,
    resolve_script_runtime,
)
from ..core.report import get_reporter

CANONICAL_AGENT_FORMAT_HINT = (
    "Use the awd-builder canonical Markdown format: YAML frontmatter with `name` and `description`, "
    "followed by the system prompt as the Markdown body. The sync step creates each selected harness's native format."
)
MEMORY_AGENT_POLICY = f"""\
This workflow has private, consent-based memory. Before relevant work, load `.awd-builder/memory/profile.json` (if present) for baseline user/context information, then consult the `{MEMORY_SKILL_NAME}` skill and recall only memories relevant to the current request. When a meaningful, potentially reusable preference, decision, convention, or fact is discovered or discussed, ask the user whether it should be saved. Never save anything without explicit approval. Follow the memory skill for every memory operation; do not silently edit the memory store or store credentials/secrets.
"""


def item_path(kind, name):
    """Return the canonical relative file path for a workflow component."""
    if kind == "agent":
        return f"{CANONICAL_AGENTS.as_posix()}/{name}.md"
    if kind == "skill":
        return f"{CANONICAL_SKILLS.as_posix()}/{name}/SKILL.md"
    return f"{CANONICAL_COMMANDS.as_posix()}/{name}.md"


_RUNTIME_ENTRYPOINTS = {
    "python": "run.py",
    "shell": "run.sh",
    "node": "run.js",
}


def _script_rel_path(script):
    name = str(script["name"])
    runtime = resolve_script_runtime(script)
    entry = _RUNTIME_ENTRYPOINTS.get(runtime, _RUNTIME_ENTRYPOINTS[DEFAULT_SCRIPT_RUNTIME])
    return (CANONICAL_SCRIPTS / name / entry).as_posix()


def build_script_prompt(script, *, sop_steps=None):
    """Build the generator prompt and target relative path to implement a canonical script."""
    import yaml

    name = str(script["name"])
    runtime = resolve_script_runtime(script)
    rel_path = _script_rel_path(script)
    spec_rel = (CANONICAL_SCRIPTS / name / "spec.yaml").as_posix()
    input_schema = yaml.safe_dump(script.get("input_schema") or {"type": "object"}, sort_keys=False).strip()
    output_schema = yaml.safe_dump(script.get("output_schema") or {"type": "object"}, sort_keys=False).strip()
    sop_section = ""
    if sop_steps:
        sop_yaml = yaml.safe_dump(list(sop_steps), sort_keys=False, allow_unicode=True).strip()
        sop_section = f"\nRelated SOP steps:\n{sop_yaml}\n"
    prompt = (
        f'Implement the deterministic {runtime} script "{name}" at `{rel_path}`.\n\n'
        f"Description: {script['description']}\n"
        f"Spec file: `{spec_rel}`\n\n"
        f"Input schema (JSON on stdin):\n{input_schema}\n\n"
        f"Output schema (JSON on stdout):\n{output_schema}\n"
        f"{sop_section}\n"
        "Requirements:\n"
        f"- Replace the starter stub in `{rel_path}` with real deterministic logic that fulfills the description and SOP rules.\n"
        "- Read a single JSON object from stdin, validate all required inputs, and write a single JSON object matching the output schema to stdout.\n"
        '- Return exit code 0 on success and non-zero (with `{"ok": false, "error": ...}` on stdout) on invalid input or failed validation.\n'
        f"- Edit only `{rel_path}`. Do not modify `{spec_rel}` or any other file.\n"
        "- Work non-interactively; do not ask questions."
    )
    return prompt, rel_path


def _format_wiring_context(scripts, gates):
    """Format matching gates and relevant scripts for inclusion in a component prompt."""
    sections = []
    if gates:
        gate_lines = ["Matching Gates (integrate these checks/approvals into the component's steps):"]
        script_map = {str(s["name"]): s for s in (scripts or [])}
        for gate in gates:
            when = str(gate.get("when", "before")).upper()
            on_fail = str(gate.get("on_fail", "block")).upper()
            if gate.get("kind") == "script":
                sname = str(gate["script"])
                sdef = script_map.get(sname) or {"name": sname}
                rel = _script_rel_path(sdef)
                gate_lines.append(f"- {gate['name']} ({when}, on_fail={on_fail}): run `{rel}` with JSON on stdin.")
            else:
                msg = gate.get("message") or gate.get("description") or "Confirm with the user before proceeding."
                gate_lines.append(f"- {gate['name']} ({when}, on_fail={on_fail}): {msg}")
        sections.append("\n".join(gate_lines))
    if scripts:
        script_lines = ["Relevant Deterministic Scripts (invoke via CLI with JSON on stdin when applicable):"]
        for script in scripts:
            rel = _script_rel_path(script)
            req_in = (script.get("input_schema") or {}).get("required") or []
            req_out = (script.get("output_schema") or {}).get("required") or []
            script_lines.append(
                f"- {script['name']} (`{rel}`): {script['description']} "
                f"(required inputs: {req_in}; required outputs: {req_out})"
            )
        sections.append("\n".join(script_lines))
    return ("\n\n".join(sections) + "\n\n") if sections else ""


def build_prompt(kind, item, agent_model=None, *, scripts=None, gates=None):
    """Build the generator prompt and target relative path for a workflow component."""
    name = str(item["name"])
    description = str(item["description"]).strip()
    instructions = (
        str(item.get("instructions") or "").strip() or "(none given; derive the details from the description)"
    )
    rel_path = item_path(kind, name)
    wiring = _format_wiring_context(scripts, gates)
    rules = (
        f"Write exactly one file: {rel_path}\n"
        "Create parent folders as needed. Do not create or change any other file.\n"
        "Work non-interactively: all details are provided above, so do not ask questions. "
        "Make reasonable choices yourself."
    )

    if kind == "agent":
        model_hint = f' Set its `model` frontmatter field to exactly "{agent_model}".' if agent_model else ""
        body = (
            f"Using the skill-creator skill's guidance on writing clear, well-scoped instructions, "
            f'create one reusable agent named "{name}".\n\n'
            f"{CANONICAL_AGENT_FORMAT_HINT}{model_hint}\n\n"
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

    return (f"{body}Description: {description}\n\nInstructions:\n{instructions}\n\n{wiring}{rules}"), rel_path


def print_step(title):
    """Print a formatted step header via the active reporter."""
    get_reporter().step(title)


def build_sop_blueprint_prompt(answers):
    """Build a domain-agnostic prompt that converts an SOP brief into a reviewable blueprint."""
    model_line = f"model: {answers['model']}\n" if answers.get("model") else ""
    harnesses_yaml = "\n".join(f"  - {h}" for h in answers["harnesses"])
    binary_refs = answers.get("sop_binary_refs") or []
    binary_section = ""
    if binary_refs:
        refs_lines = "\n".join(f"- {ref['path']} ({ref['kind']})" for ref in binary_refs)
        binary_section = f"\nAdditional visual/binary SOP files to inspect in the workspace:\n{refs_lines}\n"
    return (
        "Analyze the following Standard Operating Procedure (SOP) and propose a readable `blueprint.yaml` "
        "SOP blueprint.\n"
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
        "- Extract only the domain process under `sop:` (`summary`, `trigger`, `actors`, `steps`, `open_questions`, `onboarding`).\n"
        "- Set `agent_required: false` on purely deterministic or human-only steps, and include a short `rationale` on each step.\n"
        "- Do NOT include `agents`, `skills`, `commands`, `scripts`, `gates`, or `sop.steps[].mapping` in `blueprint.yaml`; "
        "component architecture is synthesized later by `awd-builder scaffold init`.\n\n"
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
        "      inputs: [<input>]\n"
        "      outputs: [<output>]\n"
        "      rules: [<invariant rule>]\n"
        "      exceptions: [<exception or missing-info path>]\n"
        "      approvals: [<human checkpoint>]\n"
        "      agent_required: true\n"
        "      rationale: <short reason why agentic judgment is or is not needed>\n"
    )


def build_blueprint_update_prompt(current_yaml, ingested):
    """Build a prompt to reconcile an existing SOP blueprint (blueprint.yaml) with updated SOP sources."""
    binary_refs = ingested.get("binary_refs") or []
    binary_section = ""
    if binary_refs:
        refs_lines = "\n".join(f"- {ref['path']} ({ref['kind']})" for ref in binary_refs)
        binary_section = f"\nVisual/binary SOP files to inspect:\n{refs_lines}\n"
    return (
        "Update the existing `blueprint.yaml` SOP blueprint to reflect the current Layer 1 SOP sources.\n"
        "Output ONLY valid YAML (no prose before or after, no markdown fences).\n\n"
        "Reconciliation rules:\n"
        "- Update ONLY the `sop:` section (`summary`, `trigger`, `actors`, `steps`, `open_questions`, `clarifications`, `onboarding`).\n"
        "- Preserve existing `sop.steps[].id` and `sop.onboarding.profile_fields[].key` values where still valid; bump `sop.onboarding.schema_version` if you add or change required onboarding fields or checklist items.\n"
        "- Do NOT add `agents`, `skills`, `commands`, `scripts`, `gates`, or `sop.steps[].mapping` to `blueprint.yaml`.\n"
        "- Do NOT invent policy, thresholds, or approval authority; put new gaps into `sop.open_questions`.\n"
        "- Set `sop.blueprint_approved: false` so the author can review the proposed diff.\n\n"
        f"Current blueprint YAML:\n{current_yaml}\n\n"
        f"Updated SOP text:\n{ingested.get('extracted_text') or '(see attached binary/image SOP files)'}\n"
        f"{binary_section}"
    )


def build_workflow_plan_from_blueprint_prompt(
    blueprint: dict[str, Any],
    *,
    blueprint_rel: str = "blueprint.yaml",
) -> str:
    """Build a prompt that translates an approved blueprint.yaml into workflow-plan.yaml."""
    import yaml

    harnesses = blueprint.get("harnesses") or ["claude-code"]
    harnesses_yaml = "\n".join(f"  - {h}" for h in harnesses)
    model_line = f"model: {blueprint['model']}\n" if blueprint.get("model") else ""
    sop_yaml = yaml.safe_dump({"sop": blueprint.get("sop") or {}}, sort_keys=False, allow_unicode=True)
    return (
        "Translate the following approved SOP blueprint (`blueprint.yaml`) into a runnable "
        "`workflow-plan.yaml` agentic workflow structure.\n"
        "Output ONLY valid YAML (no prose before or after, no markdown fences).\n\n"
        "Synthesis rules:\n"
        "- Do NOT include a top-level `sop:` block in `workflow-plan.yaml`; keep only `blueprint: "
        f"{blueprint_rel}` and `sop_steps: [<step-id>, ...]` provenance on components.\n"
        "- Map each SOP step to only the workflow pieces it actually needs (`agents`, `skills`, "
        "`commands`, `scripts`, `gates`). Use `scripts` and `gates` for `agent_required: false` "
        "deterministic or approval steps.\n"
        "- Every entry in `scripts` MUST be wired into the workflow: either via a `gate` (`kind: script`, "
        "`script: <script-name>`, `applies_to: [agent/<name>, skill/<name>, command/<name>]`) or explicitly "
        "referenced in a component's `instructions`.\n"
        "- Every entry in `agents`, `skills`, `commands`, and `scripts` MUST have a unique kebab-case "
        "`name` and a non-empty `description`.\n"
        "- Respect all `sop.clarifications`, `sop.onboarding`, and `sop.steps[].rules` / `approvals` / `exceptions`.\n\n"
        "Approved SOP Blueprint:\n"
        f"{sop_yaml}\n"
        "Required top-level YAML structure:\n"
        f"name: {blueprint['name']}\n"
        f"generator: {blueprint['generator']}\n"
        "harnesses:\n"
        f"{harnesses_yaml}\n"
        f"{model_line}"
        f"blueprint: {blueprint_rel}\n"
        "script_runtime: shell  # optional default for all scripts: python | node | shell (default shell)\n"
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
        "    runtime: shell  # python | node | shell (defaults to the plan-level script_runtime, else shell)\n"
        "    input_schema:\n"
        "      type: object\n"
        "      required: [<input-field>]\n"
        "    output_schema:\n"
        "      type: object\n"
        "      required: [ok]\n"
        "    sop_steps: [<kebab-case-step-id>]\n"
        "gates:\n"
        "  - name: <kebab-case>\n"
        "    kind: script\n"
        "    script: <script-name>\n"
        "    applies_to: [agent/<agent-name>, skill/<skill-name>]\n"
        "    when: before\n"
        "    on_fail: block\n"
        "    sop_steps: [<kebab-case-step-id>]\n"
        "  - name: <kebab-case>\n"
        "    kind: approval\n"
        "    applies_to: [agent/<agent-name>]\n"
        "    when: before\n"
        "    on_fail: block\n"
        "    sop_steps: [<kebab-case-step-id>]\n"
    )
