"""Shared helpers for the awd-builder commands."""

import json
import re
import shutil
import subprocess
import tempfile
from fnmatch import fnmatchcase
from pathlib import Path

import yaml

NAME_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
OPENCODE_MODEL_PATTERN = re.compile(r"^[^\s#/]+/[^\s#]+(?:#[^\s#]+)?$")
EVAL_ROUTE_PATTERN = re.compile(r"^(agent|skill|command)/(?:[a-z0-9*?]+(?:-[a-z0-9*?]+)*)$")
PLAN_FILE = "workflow-plan.yaml"
APP_PLAN_FILE = "app-workflow-plan.yaml"
EVAL_FILE = "evals/routing.yaml"
STATE_FILE = ".awd-builder/state.json"
STATE_GITIGNORE = f"/{STATE_FILE}"
MEMORY_DIR = ".awd-builder/memory"
MEMORY_FILE = f"{MEMORY_DIR}/memories.json"
MEMORY_GITIGNORE = f"/{MEMORY_DIR}/"
MEMORY_SKILL_NAME = "workflow-memory"
CANONICAL_ROOT = Path(".awd-builder/canonical")
CANONICAL_AGENTS = CANONICAL_ROOT / "agents"
CANONICAL_COMMANDS = CANONICAL_ROOT / "commands"
CANONICAL_SKILLS = CANONICAL_ROOT / "skills"
LEGACY_CANONICAL_AGENTS = Path(".agents/agents")
LEGACY_CANONICAL_COMMANDS = Path(".agents/commands")
LEGACY_CANONICAL_SKILLS = Path(".agents/skills")
ITEM_KINDS = ("agents", "skills", "commands")

PACKAGE_DIR = Path(__file__).resolve().parent
PLAN_TEMPLATE = PACKAGE_DIR / "templates" / "workflow-plan.template.yaml"
APP_PLAN_TEMPLATE = PACKAGE_DIR / "templates" / "app-workflow-plan.template.yaml"
EVAL_CREATOR_DIR = PACKAGE_DIR / "skills" / "eval-creator"
MEMORY_SKILL_DIR = PACKAGE_DIR / "skills" / MEMORY_SKILL_NAME
MEMORY_COMMAND_FILE = PACKAGE_DIR / "commands" / "memory.md"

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


class WorkflowError(Exception):
    """A problem with the plan, the eval file, or the environment that stops the run."""


def load_yaml(path):
    if not path.is_file():
        raise WorkflowError(f"file not found: {path}")
    try:
        with path.open(encoding="utf-8") as handle:
            return yaml.safe_load(handle) or {}
    except yaml.YAMLError as error:
        raise WorkflowError(f"invalid YAML in {path}: {error}") from error


def write_template(template, target, file_name, force):
    dest = target / file_name
    if dest.exists() and not force:
        raise WorkflowError(f"{dest} already exists (use --force to overwrite)")
    target.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(template, dest)
    return dest


def load_plan(path):
    plan = load_yaml(path)
    validate_plan(plan)
    return plan


def validate_plan(plan):
    if not isinstance(plan, dict):
        raise WorkflowError("the plan must be a YAML mapping")
    if not plan.get("name"):
        raise WorkflowError("the plan needs a 'name'")
    harnesses = workflow_harnesses(plan)
    if not harnesses:
        raise WorkflowError(
            f"'harnesses' must contain at least one of: {', '.join(WORKFLOW_HARNESS_NAMES)}"
        )
    generator = workflow_generator(plan)
    if generator not in GENERATOR_NAMES:
        raise WorkflowError(f"'generator' must be one of: {', '.join(GENERATOR_NAMES)}")
    default_harness = plan.get("default_harness")
    if default_harness is not None:
        normalized_default = normalize_harness_name(default_harness)
        if not isinstance(default_harness, str) or normalized_default not in harnesses:
            raise WorkflowError(
                f"'default_harness' must be one of the plan's harnesses: {', '.join(harnesses)}"
            )
    workflow_eval_exclusions(plan)
    workflow_sync_exclusions(plan)
    workflow_external_skills(plan)
    if plan.get("model") is not None:
        if generator == "opencode":
            check_opencode_model(plan["model"], "'model'")
        else:
            check_model(plan["model"], "'model'")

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
                        f"{where} must be one of: {', '.join(ANTIGRAVITY_AGENT_MODELS)} "
                        "when targeting Antigravity"
                    )


def check_folders(folders):
    if not isinstance(folders, list) or not all(isinstance(f, str) and f for f in folders):
        raise WorkflowError("'folders' must be a list of paths")
    for folder in folders:
        if Path(folder).is_absolute() or ".." in Path(folder).parts:
            raise WorkflowError(f"folder '{folder}' must be a relative path inside the project")


def check_model(value, where):
    if not isinstance(value, str) or not value.strip():
        raise WorkflowError(f"{where} must be a non-empty string, for example sonnet or opencode-go/claude-haiku-5-5")


def check_opencode_model(value, where):
    check_model(value, where)
    if not OPENCODE_MODEL_PATTERN.fullmatch(value):
        raise WorkflowError(
            f"{where} must use OpenCode's provider/model format with an optional #variant, "
            "for example opencode-go/claude-haiku-5-5"
        )


def workflow_route_exclusions(plan, section):
    """Return canonical route exclusion patterns configured under a plan section."""
    settings = plan.get(section, {})
    if settings is None:
        settings = {}
    if not isinstance(settings, dict):
        raise WorkflowError(f"'{section}' must be a mapping")
    if not all(isinstance(key, str) for key in settings):
        raise WorkflowError(f"'{section}' setting names must be strings")
    unsupported = sorted(set(settings) - {"exclude"})
    if unsupported:
        raise WorkflowError(
            f"unsupported '{section}' setting(s): {', '.join(map(str, unsupported))}; "
            "currently supported: exclude"
        )
    exclusions = settings.get("exclude", [])
    if exclusions is None:
        exclusions = []
    if not isinstance(exclusions, list) or not all(isinstance(route, str) for route in exclusions):
        raise WorkflowError(f"'{section}.exclude' must be a list of routes such as skill/spec-kit")
    invalid = [route for route in exclusions if not EVAL_ROUTE_PATTERN.fullmatch(route)]
    if invalid:
        raise WorkflowError(
            f"'{section}.exclude' routes must use agent/<pattern>, "
            "skill/<pattern>, or command/<pattern> with lowercase kebab-case or * / ? wildcards; "
            f"invalid: {', '.join(map(str, invalid))}"
        )
    if len(set(exclusions)) != len(exclusions):
        raise WorkflowError(f"'{section}.exclude' must not contain duplicate routes")
    return tuple(exclusions)


def workflow_eval_exclusions(plan):
    """Return canonical route IDs excluded from this workflow's routing evals."""
    return workflow_route_exclusions(plan, "evals")


def workflow_sync_exclusions(plan):
    """Return canonical route patterns excluded from syncing to harnesses."""
    return workflow_route_exclusions(plan, "sync")


def workflow_external_skills(plan):
    """Return (repo, skill) pairs to install during scaffold, defaulting to built-in external skills."""
    if "external_skills" not in plan or plan.get("external_skills") is None:
        return DEFAULT_EXTERNAL_SKILLS
    entries = plan["external_skills"]
    if not isinstance(entries, list):
        raise WorkflowError("'external_skills' must be a list of {repo, skill} mappings")
    result = []
    seen_skills = set()
    for entry in entries:
        if not isinstance(entry, dict):
            raise WorkflowError("each entry in 'external_skills' must be a mapping with 'repo' and 'skill'")
        unsupported = sorted(set(entry) - {"repo", "skill"})
        if unsupported:
            raise WorkflowError(
                f"unsupported 'external_skills' key(s): {', '.join(map(str, unsupported))}; "
                "supported keys: repo, skill"
            )
        repo = entry.get("repo")
        skill = entry.get("skill")
        if not isinstance(repo, str) or not repo.strip() or any(ch.isspace() for ch in repo.strip()):
            raise WorkflowError("each 'external_skills' entry needs a valid 'repo' such as anthropics/skills")
        if not isinstance(skill, str) or not NAME_PATTERN.fullmatch(skill):
            raise WorkflowError("each 'external_skills' entry needs a kebab-case 'skill' name")
        if skill in seen_skills:
            raise WorkflowError(f"'external_skills' must not contain duplicate skill '{skill}'")
        seen_skills.add(skill)
        result.append((repo.strip(), skill))
    return tuple(result)


def is_route_excluded(route, exclusions, *, include_routes=()):
    """Return True when a canonical route matches an exclusion pattern and is not explicitly included."""
    if route in include_routes:
        return False
    return any(fnmatchcase(route, pattern) for pattern in exclusions)


def is_eval_route_excluded(route, exclusions, *, include_routes=()):
    """Return True when a canonical route matches an exclusion pattern and is not explicitly included."""
    return is_route_excluded(route, exclusions, include_routes=include_routes)


def components(plan):
    """Yield (kind, item) for every agent, skill and command, with kind singular."""
    for kind in ITEM_KINDS:
        for item in plan.get(kind) or []:
            yield kind[:-1], item


def workflow_harnesses(plan):
    """Return output harnesses, with legacy `tool` plans mapped to one harness."""
    harnesses = plan.get("harnesses")
    if harnesses is None:
        tool = plan.get("tool")
        return [tool] if tool in WORKFLOW_HARNESS_NAMES else []
    if not isinstance(harnesses, list):
        raise WorkflowError("'harnesses' must be a list")
    invalid = [name for name in harnesses if name not in WORKFLOW_HARNESS_NAMES]
    if invalid:
        raise WorkflowError(
            f"unsupported harness(es): {', '.join(map(str, invalid))}; "
            f"choose from: {', '.join(WORKFLOW_HARNESS_NAMES)}"
        )
    if len(set(harnesses)) != len(harnesses):
        raise WorkflowError("'harnesses' must not contain duplicates")
    return harnesses


def workflow_generator(plan):
    """Return the CLI used to author canonical components."""
    return plan.get("generator") or plan.get("tool") or "claude-code"


def normalize_harness_name(name):
    """Map CLI aliases (such as 'agy') to canonical harness names."""
    if not isinstance(name, str):
        return name
    cleaned = name.strip()
    return HARNESS_ALIASES.get(cleaned, cleaned)


def load_state(target):
    """Load local awd-builder runtime state from .awd-builder/state.json."""
    path = Path(target) / STATE_FILE
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise WorkflowError(f"could not read state file {path}: {error}") from error
    if not isinstance(data, dict):
        raise WorkflowError(f"invalid state file: {path}")
    return data


def save_state(target, state):
    """Persist local awd-builder runtime state to .awd-builder/state.json."""
    path = Path(target) / STATE_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def resolve_active_harness(target, harnesses, plan=None):
    """Determine the active harness from local state, plan default, or harness list."""
    state = load_state(target)
    active = state.get("active_harness")
    if isinstance(active, str):
        normalized = normalize_harness_name(active)
        if normalized in harnesses:
            return normalized
    if plan and plan.get("default_harness") is not None:
        normalized_default = normalize_harness_name(plan["default_harness"])
        if normalized_default in harnesses:
            return normalized_default
    return harnesses[0] if harnesses else None


def resolve_active_agents_harness(target, harnesses, plan=None):
    """Return the active harness responsible for shared `.agents/` outputs, if any."""
    active = resolve_active_harness(target, harnesses, plan)
    if active in AGENTS_DIR_HARNESSES:
        return active
    for harness in harnesses:
        if harness in AGENTS_DIR_HARNESSES:
            return harness
    return None


def ensure_gitignore_rules(target, rules_with_comments):
    """Add ignore rules to .gitignore without replacing existing project rules."""
    path = Path(target) / ".gitignore"
    existing = path.read_text(encoding="utf-8") if path.exists() else ""
    existing_rules = {line.strip() for line in existing.splitlines()}
    additions = []
    for comment, rule in rules_with_comments:
        variants = (
            rule,
            rule.rstrip("/"),
            rule.lstrip("/"),
            rule.lstrip("/").rstrip("/"),
        )
        if any(variant in existing_rules for variant in variants):
            continue
        additions.append(f"{comment}\n{rule}\n")
        existing_rules.add(rule)
    if not additions:
        return False
    separator = "" if not existing or existing.endswith(("\n", "\r")) else "\n"
    path.write_text(existing + separator + "".join(additions), encoding="utf-8")
    return True


def find_executable(name):
    path = shutil.which(name)
    if not path:
        raise WorkflowError(f"'{name}' was not found on PATH")
    return path


def validate_eval_harness_installed(harness):
    """Fail early when the selected eval runtime CLI is unavailable."""
    if harness == "codex":
        cli = "codex"
    elif harness in TOOLS:
        cli = TOOLS[harness]["cli"]
    else:
        raise WorkflowError(f"eval execution for '{harness}' is not supported")

    try:
        return find_executable(cli)
    except WorkflowError as error:
        raise WorkflowError(
            f"the {harness} eval harness requires the '{cli}' CLI installed and available on PATH"
        ) from error


def run_checked(args, cwd):
    result = subprocess.run(
        args,
        cwd=cwd,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != 0:
        output = (result.stderr or result.stdout).strip()
        raise WorkflowError(f"command failed ({result.returncode}): {' '.join(args)}\n{output[-800:]}")
    return result


def run_agent(tool_name, prompt, cwd, *, write, timeout, model=None, agent="build"):
    """Send one non-interactive prompt to the chosen agentic CLI.

    write=True lets the agent edit files. write=False runs in read-only mode.
    model=None uses the CLI's default model.
    Returns (returncode, stdout, stderr).
    """
    tool = TOOLS[tool_name]
    exe = find_executable(tool["cli"])
    model_args = ["--model", model] if model else []

    if tool_name == "claude-code":
        args = [exe, "-p", "--permission-mode", "acceptEdits" if write else "plan", *model_args]
        return _run(args, cwd, {"input": prompt}, timeout)

    if tool_name == "codex":
        args = [
            exe,
            "exec",
            "--sandbox",
            "workspace-write" if write else "read-only",
            "--ephemeral",
            "--skip-git-repo-check",
            *model_args,
            "-",
        ]
        return _run(args, cwd, {"input": prompt}, timeout)

    if tool_name == "antigravity":
        args = [
            exe,
            "-p",
            prompt,
            "--output-format",
            "json",
            "--mode",
            "accept-edits" if write else "plan",
            *model_args,
        ]
        code, stdout, stderr = _run(args, cwd, {"stdin": subprocess.DEVNULL}, timeout)
        if code != 0:
            return code, stdout, stderr
        try:
            payload = json.loads(stdout)
        except (TypeError, json.JSONDecodeError):
            return 1, "", stderr or "Antigravity returned invalid JSON output"
        if not isinstance(payload, dict):
            return 1, "", stderr or "Antigravity returned an invalid JSON response"
        if payload.get("status") != "SUCCESS":
            detail = payload.get("error") or f"Antigravity finished with status {payload.get('status', 'unknown')}"
            return 1, "", "\n".join(part for part in (stderr, str(detail)) if part)
        response = payload.get("response")
        if not isinstance(response, str):
            return 1, "", stderr or "Antigravity returned no response text"
        return code, response, stderr

    with tempfile.TemporaryDirectory() as temp_dir:
        prompt_file = Path(temp_dir) / "prompt.md"
        prompt_file.write_text(prompt, encoding="utf-8")
        args = [exe, "run"]
        if tool_name == "opencode" and agent:
            # Ignore a project's workflow default agent (for example, game-producer)
            # for awd-builder automation; use OpenCode's standard build agent.
            args += ["--agent", agent]
        if write:
            args.append("--auto")
        args += [*model_args, "--file", str(prompt_file), "Follow the attached instructions."]
        return _run(args, cwd, {"stdin": subprocess.DEVNULL}, timeout)


def run_codex_eval(prompt, cwd, *, timeout):
    """Run one routing case with Codex in a non-interactive read-only sandbox."""
    exe = find_executable("codex")
    args = [
        exe,
        "exec",
        "--sandbox",
        "read-only",
        "--ephemeral",
        "--skip-git-repo-check",
        "-",
    ]
    return _run(args, cwd, {"input": prompt}, timeout)


def _run(args, cwd, stdin_options, timeout):
    try:
        result = subprocess.run(
            args,
            cwd=cwd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            **stdin_options,
        )
    except subprocess.TimeoutExpired as error:
        raise WorkflowError(f"agent timed out after {timeout}s") from error
    return result.returncode, result.stdout, result.stderr
