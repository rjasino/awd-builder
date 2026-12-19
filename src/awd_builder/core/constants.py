"""Shared constants, patterns, paths, and harness definitions."""

import re
from pathlib import Path

NAME_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
OPENCODE_MODEL_PATTERN = re.compile(r"^[^\s#/]+/[^\s#]+(?:#[^\s#]+)?$")
EVAL_ROUTE_PATTERN = re.compile(r"^(agent|skill|command)/(?:[a-z0-9*?]+(?:-[a-z0-9*?]+)*)$")

PLAN_FILE = "workflow-plan.yaml"
BLUEPRINT_FILE = "blueprint.yaml"
APP_PLAN_FILE = "app-workflow-plan.yaml"
SOP_SOURCE_KINDS = ("text", "docx", "pdf", "image", "clarifications")
EVAL_FILE = "evals/routing.yaml"
OUTCOME_EVAL_FILE = "evals/outcomes.yaml"
EVAL_SUITES = ("routing", "outcomes", "all")
STATE_FILE = ".awd-builder/state.json"
STATE_GITIGNORE = f"/{STATE_FILE}"
MEMORY_DIR = ".awd-builder/memory"
MEMORY_FILE = f"{MEMORY_DIR}/memories.json"
MEMORY_GITIGNORE = f"/{MEMORY_DIR}/"
MEMORY_SKILL_NAME = "workflow-memory"
RUNS_DIR = ".awd-builder/runs"
TRACE_FILE = f"{RUNS_DIR}/trace.jsonl"
RUNS_GITIGNORE = f"/{RUNS_DIR}/"
TRACE_SKILL_NAME = "workflow-trace"

CANONICAL_ROOT = Path(".awd-builder/canonical")
CANONICAL_AGENTS = CANONICAL_ROOT / "agents"
CANONICAL_COMMANDS = CANONICAL_ROOT / "commands"
CANONICAL_SKILLS = CANONICAL_ROOT / "skills"
CANONICAL_SCRIPTS = CANONICAL_ROOT / "scripts"
CANONICAL_GATES = CANONICAL_ROOT / "gates"
CANONICAL_MANIFEST = Path(".awd-builder/canonical-manifest.json")
LEGACY_CANONICAL_AGENTS = Path(".agents/agents")
LEGACY_CANONICAL_COMMANDS = Path(".agents/commands")
LEGACY_CANONICAL_SKILLS = Path(".agents/skills")
ITEM_KINDS = ("agents", "skills", "commands")
SCRIPT_RUNTIMES = ("python", "shell", "node")
DEFAULT_SCRIPT_RUNTIME = "shell"


def resolve_script_runtime(script, plan=None):
    """Return a script's runtime: its own `runtime`, else the plan's `script_runtime`, else shell."""
    runtime = script.get("runtime")
    if runtime is None and plan:
        runtime = plan.get("script_runtime")
    return runtime if runtime is not None else DEFAULT_SCRIPT_RUNTIME


def resolved_scripts(plan):
    """Return the plan's script definitions with `runtime` resolved (copies; plan is not mutated)."""
    return [
        {**script, "runtime": resolve_script_runtime(script, plan)}
        for script in (plan.get("scripts") or [])
    ]
GATE_KINDS = ("script", "approval")
GATE_PHASES = ("before", "after")
GATE_FAIL_ACTIONS = ("block", "escalate")

PACKAGE_DIR = Path(__file__).resolve().parent.parent
RESOURCES_DIR = PACKAGE_DIR / "resources"
PLAN_TEMPLATE = RESOURCES_DIR / "templates" / "workflow-plan.template.yaml"
PLAN_PRESETS = {
    "general": PLAN_TEMPLATE,
    "operations": RESOURCES_DIR / "templates" / "presets" / "operations.yaml",
    "research": RESOURCES_DIR / "templates" / "presets" / "research.yaml",
    "software": RESOURCES_DIR / "templates" / "presets" / "software.yaml",
}
APP_PLAN_TEMPLATE = RESOURCES_DIR / "templates" / "app-workflow-plan.template.yaml"
EVAL_CREATOR_SKILL_NAME = "eval-creator"
EVAL_CREATOR_DIR = RESOURCES_DIR / "skills" / EVAL_CREATOR_SKILL_NAME
MEMORY_SKILL_DIR = RESOURCES_DIR / "skills" / MEMORY_SKILL_NAME
MEMORY_COMMAND_FILE = RESOURCES_DIR / "commands" / "memory.md"
TRACE_SKILL_DIR = RESOURCES_DIR / "skills" / TRACE_SKILL_NAME
ENHANCE_SKILL_NAME = "workflow-enhance"
ENHANCE_SKILL_DIR = RESOURCES_DIR / "skills" / ENHANCE_SKILL_NAME
ENHANCE_COMMAND_FILE = RESOURCES_DIR / "commands" / "enhance.md"

TOOLS = {
    "claude-code": {
        "label": "Claude Code",
        "cli": "claude",
        "skills_agent": "claude-code",
        "agents_dir": ".claude/agents",
        "commands_dir": ".claude/commands",
        "skills_dir": ".claude/skills",
    },
    "opencode": {
        "label": "OpenCode",
        "cli": "opencode",
        "skills_agent": "opencode",
        "agents_dir": ".opencode/agents",
        "commands_dir": ".opencode/commands",
        "skills_dir": ".opencode/skills",
    },
    "codex": {
        "label": "Codex",
        "cli": "codex",
        "skills_agent": "codex",
        "agents_dir": LEGACY_CANONICAL_AGENTS.as_posix(),
        "commands_dir": LEGACY_CANONICAL_COMMANDS.as_posix(),
        "skills_dir": LEGACY_CANONICAL_SKILLS.as_posix(),
    },
    "antigravity": {
        "label": "Google Antigravity",
        "cli": "agy",
        "skills_agent": "antigravity",
        "agents_dir": LEGACY_CANONICAL_AGENTS.as_posix(),
        "commands_dir": LEGACY_CANONICAL_COMMANDS.as_posix(),
        "skills_dir": LEGACY_CANONICAL_SKILLS.as_posix(),
    },
}

# Keep HARNESS_NAMES as the Spec Kit/app integration set. Workflow plans have
# their own targets because Antigravity is not a Spec Kit integration.
HARNESS_NAMES = (
    "opencode",
    "claude-code",
    "codex",
    "github-copilot",
    "pi",
    "cursor",
)
WORKFLOW_HARNESS_NAMES = (*HARNESS_NAMES, "antigravity")
HARNESS_ALIASES = {"agy": "antigravity"}
AGENTS_DIR_HARNESSES = ("antigravity", "opencode", "codex", "github-copilot", "pi")
GENERATOR_NAMES = tuple(TOOLS)
EVAL_HARNESS_NAMES = ("opencode", "claude-code", "codex", "antigravity")
ANTIGRAVITY_AGENT_MODELS = ("inherit", "flash", "pro")
DEFAULT_EXTERNAL_SKILLS = (
    ("anthropics/skills", "skill-creator"),
    ("softaworks/agent-toolkit", "command-creator"),
)
DEFAULT_EXCLUDED_ROUTES = (f"skill/{EVAL_CREATOR_SKILL_NAME}",)

CAPABILITY_LEVELS = ("native", "instruction", "partial", "unsupported")

HARNESS_CAPABILITIES = {
    "claude-code": {
        "agents": "native",
        "skills": "native",
        "commands": "native",
        "script_gates": "native",
        "approval_gates": "native",
        "multimodal_sop": "native",
        "notes": "Supports native agents, skills, commands, and gate definitions.",
    },
    "opencode": {
        "agents": "native",
        "skills": "native",
        "commands": "native",
        "script_gates": "native",
        "approval_gates": "native",
        "multimodal_sop": "native",
        "notes": "Supports native subagents, skills, commands, and gate definitions.",
    },
    "antigravity": {
        "agents": "native",
        "skills": "native",
        "commands": "native",
        "script_gates": "partial",
        "approval_gates": "partial",
        "multimodal_sop": "native",
        "notes": "Command routes rely on prompt-level gate enforcement.",
    },
    "codex": {
        "agents": "native",
        "skills": "native",
        "commands": "native",
        "script_gates": "instruction",
        "approval_gates": "instruction",
        "multimodal_sop": "native",
        "notes": "Gates rely on prompt-level enforcement.",
    },
    "github-copilot": {
        "agents": "native",
        "skills": "native",
        "commands": "native",
        "script_gates": "instruction",
        "approval_gates": "instruction",
        "multimodal_sop": "unsupported",
        "notes": "Gates rely on prompt-level enforcement.",
    },
    "pi": {
        "agents": "partial",
        "skills": "native",
        "commands": "native",
        "script_gates": "instruction",
        "approval_gates": "instruction",
        "multimodal_sop": "unsupported",
        "notes": "Agents project as skills; gates rely on prompt-level enforcement.",
    },
    "cursor": {
        "agents": "native",
        "skills": "native",
        "commands": "native",
        "script_gates": "instruction",
        "approval_gates": "instruction",
        "multimodal_sop": "unsupported",
        "notes": "Gates rely on prompt-level enforcement.",
    },
}
