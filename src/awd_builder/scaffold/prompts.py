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
