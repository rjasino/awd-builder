"""Shared constants, patterns, paths, and harness definitions."""

import re
from pathlib import Path

from .harnesses import HARNESS_SPECS

NAME_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
OPENCODE_MODEL_PATTERN = re.compile(r"^[^\s#/]+/[^\s#]+(?:#[^\s#]+)?$")
EVAL_ROUTE_PATTERN = re.compile(r"^(agent|skill|command)/(?:[a-z0-9*?]+(?:-[a-z0-9*?]+)*)$")

PLAN_FILE = "workflow-plan.yaml"
BLUEPRINT_FILE = "blueprint.yaml"
APP_PLAN_FILE = "app-workflow-plan.yaml"
SOP_SOURCE_KINDS = ("text", "docx", "pdf", "image", "clarifications")
EVAL_FILE = "evals/routing.yaml"
HOLDOUT_EVAL_FILE = "evals/holdout.yaml"
FRESH_EVAL_FILE = "evals/fresh.yaml"
EVAL_SET_FILES = {
    "frozen": EVAL_FILE,
    "holdout": HOLDOUT_EVAL_FILE,
    "fresh": FRESH_EVAL_FILE,
}
EVAL_SETS = tuple(EVAL_SET_FILES.keys())
EVAL_RESULTS_DIR = "evals/results"
EVAL_COMPARISON_FILE = f"{EVAL_RESULTS_DIR}/comparison.md"
EVAL_CASE_TYPES = ("positive", "paraphrase", "near-miss", "none")
EVAL_CASE_STATUSES = ("approved", "proposed")
DEFAULT_EVAL_THRESHOLD = 90.0
DEFAULT_EVAL_CRITICAL_THRESHOLD = 100.0
OUTCOME_EVAL_FILE = "evals/outcomes.yaml"
EVAL_SUITES = ("routing", "outcomes", "all")
STATE_FILE = ".awd-builder/state.json"
STATE_GITIGNORE = f"/{STATE_FILE}"
MEMORY_DIR = ".awd-builder/memory"
MEMORY_FILE = f"{MEMORY_DIR}/memories.json"
PROFILE_FILE = f"{MEMORY_DIR}/profile.json"
MEMORY_GITIGNORE = f"/{MEMORY_DIR}/"
MEMORY_SKILL_NAME = "workflow-memory"
ONBOARDING_SKILL_NAME = "workflow-onboarding"
ONBOARDING_FIELD_TYPES = ("string", "boolean", "list", "choice")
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
ONBOARDING_SCHEMA_FILE = CANONICAL_ROOT / "onboarding.yaml"
CANONICAL_MANIFEST = Path(".awd-builder/canonical-manifest.json")
EXTERNAL_SKILLS_MANIFEST = Path(".awd-builder/external-skills-manifest.json")
SYNC_MANIFEST_GITIGNORE = "/.awd-builder/sync-manifest.json"
EXTERNAL_SKILLS_MANIFEST_GITIGNORE = f"/{EXTERNAL_SKILLS_MANIFEST.as_posix()}"
HARNESS_OUTPUT_GITIGNORE_RULES = (
    "/.agents/",
    "/.claude/",
    "/.codex/",
    "/.opencode/",
    "/.cursor/",
    "/.pi/",
    "/.github/agents/",
    "/.github/prompts/",
)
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
ONBOARDING_SKILL_DIR = RESOURCES_DIR / "skills" / ONBOARDING_SKILL_NAME
ONBOARDING_COMMAND_FILE = RESOURCES_DIR / "commands" / "onboard.md"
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
HARNESS_NAMES = tuple(
    name for name, spec in HARNESS_SPECS.items() if spec.speckit_key is not None
)
WORKFLOW_HARNESS_NAMES = tuple(HARNESS_SPECS.keys())
HARNESS_ALIASES = {
    alias: spec.name
    for spec in HARNESS_SPECS.values()
    for alias in spec.aliases
}
AGENTS_DIR_HARNESSES = tuple(
    name for name, spec in HARNESS_SPECS.items() if spec.uses_agents_dir
)
GENERATOR_NAMES = tuple(TOOLS)
EVAL_HARNESS_NAMES = ("opencode", "claude-code", "codex", "antigravity")
ANTIGRAVITY_AGENT_MODELS = ("inherit", "flash", "pro")
DEFAULT_EXTERNAL_SKILLS = (
    ("anthropics/skills", "skill-creator"),
    ("softaworks/agent-toolkit", "command-creator"),
)
CUSTOM_BUILDER_SKILLS: tuple[str, ...] = (EVAL_CREATOR_SKILL_NAME,)
DEFAULT_EXCLUDED_ROUTES: tuple[str, ...] = tuple(
    f"skill/{name}" for name in CUSTOM_BUILDER_SKILLS
)

CAPABILITY_LEVELS = ("native", "instruction", "partial", "unsupported")

HARNESS_CAPABILITIES = {
    name: dict(spec.capabilities) for name, spec in HARNESS_SPECS.items()
}
