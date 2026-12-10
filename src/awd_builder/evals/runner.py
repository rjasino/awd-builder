"""Runtime execution of routing eval cases."""

import tempfile
from contextlib import contextmanager, redirect_stdout
from io import StringIO
from pathlib import Path

from ..core.constants import (
    AGENTS_DIR_HARNESSES,
    CANONICAL_AGENTS,
    CANONICAL_COMMANDS,
    CANONICAL_SKILLS,
    EVAL_HARNESS_NAMES,
)
from ..core.errors import WorkflowError
from ..core.harnesses import resolve_active_agents_harness
from ..core.process import run_agent, run_codex_eval
from ..plan.exclusions import (
    is_eval_route_excluded,
    workflow_eval_exclusions,
    workflow_explicit_eval_exclusions,
    workflow_harnesses,
)
from ..sync.engine import sync_workflow
from ..sync.manifest import SYNC_MANIFEST, load_manifest, manifest_outputs
from ..sync.outputs import is_component_excluded
from .cases import parse_route
from .components import populate_eval_workspace

DEFAULT_TIMEOUT = 300
ROUTING_PROMPT = """\
ROUTING TEST ONLY. Do not carry out the request below, do not use any tools, and do not create or edit files.

Current canonical workflow components (use these IDs and descriptions):
{catalog}

Decide which single agent, skill, or command in this project should handle the request. Commands are explicitly invoked;
choose one only if the request explicitly invokes that command. If none fits, choose none.
Some harnesses expose canonical agents and commands as fallback skills named `awd-agent-<name>` and
`awd-command-<name>`. These are packaging aliases, not separate canonical routes: report them as
`agent/<name>` and `command/<name>`, respectively.

<request>
{prompt}
</request>

Reply with exactly one line and nothing else, in one of these forms:
ROUTE: agent/<name>
ROUTE: skill/<name>
ROUTE: command/<name>
ROUTE: none
"""


def run_eval_harness(harness, prompt, target, timeout):
    """Run a routing prompt using the selected harness's non-interactive runtime."""
    if harness == "codex":
        return run_codex_eval(prompt, target, timeout=timeout)
    return run_agent(
        harness,
        prompt,
        target,
        write=False,
        timeout=timeout,
        model=None,
        agent=None,
    )


def _has_excluded_canonical_components(target, exclusions):
    """Return True if any canonical component on disk matches `exclusions`."""
    if not exclusions:
        return False
    target = Path(target)
    agents_dir = target / CANONICAL_AGENTS
    if agents_dir.is_dir() and any(
        is_component_excluded("agent", src, exclusions) for src in agents_dir.glob("*.md")
    ):
        return True
    commands_dir = target / CANONICAL_COMMANDS
    if commands_dir.is_dir() and any(
        is_component_excluded("command", src, exclusions) for src in commands_dir.glob("*.md")
    ):
        return True
    skills_dir = target / CANONICAL_SKILLS
    if skills_dir.is_dir() and any(
        is_eval_route_excluded(f"skill/{skill_file.parent.name}", exclusions)
        for skill_file in skills_dir.rglob("SKILL.md")
    ):
        return True
    return False


def _has_excluded_managed_outputs(target, exclusions):
    """Return True if a sync-managed harness output matches an excluded route."""
    if not exclusions:
        return False
    target = Path(target)
    files = load_manifest(target / SYNC_MANIFEST)
    for relative, output in manifest_outputs(target, files):
        if not output.is_file():
            continue
        parts = Path(relative).parts
        route = None
        if "skills" in parts:
            index = parts.index("skills")
            if index + 1 < len(parts):
                name = parts[index + 1]
                if name.startswith("awd-agent-"):
                    route = f"agent/{name[len('awd-agent-'):]}"
                elif name.startswith("awd-command-"):
                    route = f"command/{name[len('awd-command-'):]}"
                else:
                    route = f"skill/{name}"
        elif "agents" in parts:
            name = Path(relative).stem.removesuffix(".agent")
            route = f"agent/{name}"
        elif "commands" in parts or "prompts" in parts:
            name = Path(relative).stem.removesuffix(".prompt")
            route = f"command/{name}"
        if route and is_eval_route_excluded(route, exclusions):
            return True
    return False


@contextmanager
def eval_runtime_workspace(target, plan, harness):
    """Run excluded-component or non-active-.agents evals in an isolated synced copy."""
    needs_isolation = bool(workflow_explicit_eval_exclusions(plan)) or _has_excluded_canonical_components(
        target, workflow_eval_exclusions(plan)
    ) or _has_excluded_managed_outputs(target, workflow_eval_exclusions(plan))
    if not needs_isolation and harness in AGENTS_DIR_HARNESSES:
        active_agents = resolve_active_agents_harness(target, workflow_harnesses(plan), plan)
        needs_isolation = active_agents != harness
    if not needs_isolation:
        yield Path(target)
        return

    with tempfile.TemporaryDirectory(prefix="awd-builder-evals-run-") as temp:
        workspace = Path(temp)
        populate_eval_workspace(target, workspace, plan)
        with redirect_stdout(StringIO()):
            sync_workflow(
                workspace,
                [harness],
                active_agents_harness=harness if harness in AGENTS_DIR_HARNESSES else None,
            )
        yield workspace


def resolve_eval_harness(plan, requested=None):
    """Validate and return the requested eval harness name."""
    selected = workflow_harnesses(plan)
    if requested is None:
        raise WorkflowError("`--harness` is required for `evals run`")
    if requested not in selected:
        raise WorkflowError(f"harness '{requested}' is not selected in workflow-plan.yaml")
    if requested not in EVAL_HARNESS_NAMES:
        raise WorkflowError(
            f"eval execution for '{requested}' is not supported yet; supported eval harnesses are: "
            f"{', '.join(EVAL_HARNESS_NAMES)}"
        )
    return requested


def execute_routing_cases(eval_harness, cases, catalog, fallback_aliases, target, timeout):
    """Execute routing eval cases against eval_harness and return (failed_ids, results)."""
    failed = []
    results = []
    for case in cases:
        try:
            code, stdout, stderr = run_eval_harness(
                eval_harness,
                ROUTING_PROMPT.format(prompt=case["prompt"], catalog=catalog),
                target,
                timeout,
            )
        except WorkflowError as error:
            code, stdout, stderr = None, "", str(error)

        reported_route = parse_route(stdout)
        actual = fallback_aliases.get(reported_route, reported_route)
        passed = actual == case["expected"]
        results.append({
            "id": case["id"],
            "prompt": case["prompt"],
            "expected": case["expected"],
            "actual": actual,
            "passed": passed,
            "returncode": code,
            "stdout": stdout,
            "stderr": stderr,
        })
        print(f"[{'PASS' if passed else 'FAIL'}] {case['id']}: expected {case['expected']}, got {actual or 'no route'}")
        if not passed:
            failed.append(case["id"])
            if code not in (0, None) or actual is None:
                detail = "\n".join(part for part in (stderr.strip(), stdout.strip()) if part)[-200:]
                if detail:
                    print(f"       {detail}")
    return failed, results
