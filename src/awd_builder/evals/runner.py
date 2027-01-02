"""Runtime execution of routing eval cases."""

import shutil
import tempfile
from collections import Counter
from contextlib import contextmanager
from pathlib import Path

from ..core.constants import (
    AGENTS_DIR_HARNESSES,
    CANONICAL_AGENTS,
    CANONICAL_COMMANDS,
    CANONICAL_SKILLS,
    DEFAULT_EVAL_CRITICAL_THRESHOLD,
    DEFAULT_EVAL_THRESHOLD,
    EVAL_HARNESS_NAMES,
)
from ..core.errors import WorkflowError
from ..core.harnesses import resolve_active_agents_harness
from ..core.process import run_agent
from ..core.report import Reporter, use_reporter
from ..plan.exclusions import (
    is_route_excluded,
    workflow_eval_exclusions,
    workflow_explicit_eval_exclusions,
    workflow_harnesses,
)
from ..sync.engine import sync_workflow
from ..sync.manifest import SYNC_MANIFEST, load_manifest, manifest_outputs
from ..sync.outputs import is_component_excluded
from .components import populate_eval_workspace
from .traces import detect_route_from_output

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


def run_eval_harness(harness, prompt, target, timeout, *, model=None):
    """Run a routing prompt using the selected harness's non-interactive runtime."""
    return run_agent(
        harness,
        prompt,
        target,
        write=False,
        timeout=timeout,
        model=model,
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
        is_route_excluded(f"skill/{skill_file.parent.name}", exclusions)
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
        if route and is_route_excluded(route, exclusions):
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
        with use_reporter(Reporter(quiet=True)):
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


@contextmanager
def _trial_workspace(target, isolate):
    """Yield a pristine copy of `target` for isolated multi-trial execution."""
    if not isolate:
        yield Path(target)
        return
    with tempfile.TemporaryDirectory(prefix="awd-builder-evals-trial-") as temp:
        workspace = Path(temp) / "workspace"
        shutil.copytree(target, workspace, symlinks=True)
        yield workspace


def execute_routing_cases(
    eval_harness,
    cases,
    catalog,
    fallback_aliases,
    target,
    timeout,
    *,
    trials=1,
    threshold=DEFAULT_EVAL_THRESHOLD,
    critical_threshold=DEFAULT_EVAL_CRITICAL_THRESHOLD,
    model=None,
):
    """Execute routing eval cases for `trials` iterations and return (failed_ids, results)."""
    failed = []
    results = []
    for case in cases:
        must_not = list(case.get("must_not") or [])
        case_type = case.get("type") or ("none" if case["expected"] == "none" else "positive")
        is_critical = bool(case.get("critical", False))
        required_pct = critical_threshold if is_critical else threshold
        required_ratio = required_pct / 100.0

        trial_results = []
        for trial_idx in range(1, trials + 1):
            with _trial_workspace(target, isolate=trials > 1) as trial_target:
                try:
                    code, stdout, stderr = run_eval_harness(
                        eval_harness,
                        ROUTING_PROMPT.format(prompt=case["prompt"], catalog=catalog),
                        trial_target,
                        timeout,
                        model=model,
                    )
                except WorkflowError as error:
                    code, stdout, stderr = None, "", str(error)

            detection = detect_route_from_output(eval_harness, stdout, fallback_aliases)
            actual = detection["actual"]
            observed_canon = {
                fallback_aliases.get(r, r) for r in detection["observed_calls"]
            }
            if actual and actual != "none":
                observed_canon.add(actual)
            violated_must_not = [r for r in must_not if r in observed_canon]

            if case_type == "none":
                passed = (code == 0) and (actual == "none") and not violated_must_not
            else:
                passed = (code == 0) and (actual == case["expected"]) and not violated_must_not

            trial_results.append({
                "trial": trial_idx,
                "actual": actual,
                "reported_route": detection["reported_route"],
                "trace_route": detection["trace_route"],
                "detection_source": detection["detection_source"],
                "observed_calls": detection["observed_calls"],
                "mismatch_flagged": detection["mismatch_flagged"],
                "violated_must_not": violated_must_not,
                "passed": passed,
                "returncode": code,
                "stdout": stdout,
                "stderr": stderr,
            })

        passed_count = sum(1 for t in trial_results if t["passed"])
        failed_count = trials - passed_count
        pass_rate = passed_count / trials if trials else 0.0
        gate_passed = pass_rate >= required_ratio

        actual_counts = Counter(t["actual"] for t in trial_results)
        representative_actual = actual_counts.most_common(1)[0][0] if actual_counts else None
        representative_trial = next(
            (t for t in trial_results if not t["passed"]),
            trial_results[0],
        )
        detection_source = representative_trial["detection_source"]
        mismatch_flagged = any(t["mismatch_flagged"] for t in trial_results)
        violated_any = sorted({r for t in trial_results for r in t["violated_must_not"]})

        results.append({
            "id": case["id"],
            "prompt": case["prompt"],
            "expected": case["expected"],
            "route": case.get("route", case["expected"]),
            "type": case_type,
            "critical": is_critical,
            "must_not": must_not,
            "status": case.get("status", "approved"),
            "actual": representative_actual,
            "detection_source": detection_source,
            "mismatch_flagged": mismatch_flagged,
            "violated_must_not": violated_any,
            "trials": trials,
            "passed_count": passed_count,
            "failed_count": failed_count,
            "pass_rate": pass_rate,
            "required_threshold": required_ratio,
            "gate_passed": gate_passed,
            "passed": gate_passed,
            "returncode": representative_trial["returncode"],
            "stdout": representative_trial["stdout"],
            "stderr": representative_trial["stderr"],
            "trial_results": trial_results,
        })
        rate_display = f" ({passed_count}/{trials})" if trials > 1 else ""
        crit_display = " [critical]" if is_critical else ""
        print(
            f"[{'PASS' if gate_passed else 'FAIL'}] {case['id']}{crit_display}{rate_display}: "
            f"expected {case['expected']}, got {representative_actual or 'no route'}"
        )
        if not gate_passed:
            failed.append(case["id"])
            if representative_trial["returncode"] not in (0, None) or representative_actual is None:
                detail = "\n".join(
                    part
                    for part in (
                        representative_trial["stderr"].strip(),
                        representative_trial["stdout"].strip(),
                    )
                    if part
                )[-200:]
                if detail:
                    print(f"       {detail}")
    return failed, results
