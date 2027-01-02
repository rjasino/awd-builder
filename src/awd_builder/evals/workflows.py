"""High-level eval workflows: init, run, diagnose, compare, and promote."""

from __future__ import annotations

import hashlib
import shutil
import tempfile
from pathlib import Path

from ..core.constants import (
    CANONICAL_AGENTS,
    CANONICAL_COMMANDS,
    CANONICAL_SKILLS,
    DEFAULT_EVAL_CRITICAL_THRESHOLD,
    DEFAULT_EVAL_THRESHOLD,
    EVAL_CREATOR_DIR,
    EVAL_FILE,
    EVAL_HARNESS_NAMES,
    FRESH_EVAL_FILE,
    OUTCOME_EVAL_FILE,
    PLAN_FILE,
    TOOLS,
)
from ..core.errors import WorkflowError
from ..core.process import run_agent, validate_eval_harness_installed
from ..core.report import get_reporter
from ..plan.exclusions import workflow_eval_exclusions, workflow_generator, workflow_harnesses
from ..plan.loader import load_plan
from ..plan.model import resolve_generator_model
from ..sync.engine import ensure_canonical_layout
from .analysis import analyze_in_isolation
from .cases import (
    append_proposed_cases,
    fallback_route_aliases,
    load_cases,
    mark_cases_proposed,
    promote_cases,
)
from .compare import (
    build_comparison_matrix,
    write_comparison_report,
)
from .components import (
    format_component_catalog,
    format_eval_exclusions,
    load_canonical_components,
    populate_eval_workspace,
    snapshot_components,
)
from .outcomes import execute_outcome_cases, load_outcome_cases, save_outcome_report
from .report import (
    default_comparison_path,
    default_harness_outcomes_path,
    default_harness_results_path,
    default_harness_summary_path,
    resolve_eval_set_path,
    save_results,
    save_summary,
)
from .runner import (
    ROUTING_PROMPT,
    eval_runtime_workspace,
    execute_routing_cases,
    resolve_eval_harness,
)

EVAL_CREATION_PROMPT = """\
Use the eval-creator skill in this project to create a comprehensive workflow-wide routing eval suite.

Use `{plan}` for workflow metadata only. The current component source of truth is under
`{agents}`, `{skills}`, and `{commands}`; inspect those canonical files and do not use the plan's component lists,
which may be stale. Write exactly one file: `{evals}`.
Create parent folders as needed. Do not create, edit, or run anything else.
Read `{skill}` and follow its case-generation guidance and YAML schema. The current canonical routing catalog is:
{catalog}
Explicitly excluded routes (never create cases for these):
{exclusions}
Only use routes in the catalog above; every expected route must refer to one of them (or be `none`).
Make the prompts realistic and self-contained.
"""


def _validate_run_thresholds(trials: int, threshold: float, critical_threshold: float) -> None:
    if not isinstance(trials, int) or trials < 1:
        raise WorkflowError(f"--trials must be an integer >= 1 (got {trials!r})")
    if not (0.0 <= threshold <= 100.0):
        raise WorkflowError(f"--threshold must be between 0 and 100 (got {threshold!r})")
    if not (0.0 <= critical_threshold <= 100.0):
        raise WorkflowError(
            f"--critical-threshold must be between 0 and 100 (got {critical_threshold!r})"
        )


def _resolve_requested_harnesses(plan, args) -> list[str]:
    if getattr(args, "all_harnesses", False):
        configured = [h for h in workflow_harnesses(plan) if h in EVAL_HARNESS_NAMES]
        if not configured:
            raise WorkflowError(
                "no eval-capable harnesses are configured in workflow-plan.yaml; "
                f"supported: {', '.join(EVAL_HARNESS_NAMES)}"
            )
        return configured

    raw_harness = getattr(args, "harness", None)
    if raw_harness is None:
        return [resolve_eval_harness(plan, None)]
    if isinstance(raw_harness, str):
        requested = [raw_harness]
    else:
        requested = list(raw_harness)
    if not requested:
        return [resolve_eval_harness(plan, None)]
    # Preserve order while deduplicating
    unique = list(dict.fromkeys(requested))
    return [resolve_eval_harness(plan, name) for name in unique]


def init(args):
    """Generate routing eval cases for a workflow without overwriting approved cases by default."""
    reporter = get_reporter()
    target = Path(args.path).resolve()
    plan_path = (target / args.plan).resolve()
    requested_set = getattr(args, "eval_set", None)
    append_mode = bool(getattr(args, "append", False))
    force = bool(getattr(args, "force", False))

    frozen_path = (target / EVAL_FILE).resolve()
    if requested_set == "holdout":
        raise WorkflowError("`evals init` never writes to the protected holdout set")
    if requested_set is None:
        if frozen_path.exists() and not force and not append_mode:
            eval_set = "fresh"
        else:
            eval_set = "frozen"
    else:
        eval_set = requested_set

    evals_rel = resolve_eval_set_path(eval_set)
    evals_path = (target / evals_rel).resolve()

    plan = load_plan(plan_path)
    ensure_canonical_layout(target)
    inventory = load_canonical_components(target, plan)

    if eval_set == "frozen" and evals_path.exists() and not force and not append_mode:
        raise WorkflowError(
            f"{evals_path} already exists; use --set fresh, --append, or --force to overwrite"
        )

    generator = workflow_generator(plan)
    eval_creator_rel = f"{TOOLS[generator]['skills_dir']}/eval-creator/SKILL.md"
    prompt = EVAL_CREATION_PROMPT.format(
        plan=PLAN_FILE,
        evals=evals_rel,
        agents=CANONICAL_AGENTS.as_posix(),
        skills=CANONICAL_SKILLS.as_posix(),
        commands=CANONICAL_COMMANDS.as_posix(),
        skill=eval_creator_rel,
        catalog=format_component_catalog(inventory),
        exclusions=format_eval_exclusions(plan),
    )
    if args.dry_run:
        reporter.info(
            f"Would generate routing evals ({eval_set}) for '{plan['name']}' with {generator} in {target}"
        )
        reporter.info("(dry run: no agent call or files changed)")
        reporter.info("\n== Prompt ==")
        reporter.info(prompt)
        return 0

    try:
        with tempfile.TemporaryDirectory(prefix="awd-builder-evals-init-") as temp:
            workspace = Path(temp)
            populate_eval_workspace(
                target,
                workspace,
                plan,
                include_routes=("skill/eval-creator",),
            )
            eval_creator_dst = workspace / TOOLS[generator]["skills_dir"] / "eval-creator"
            if not eval_creator_dst.exists() and EVAL_CREATOR_DIR.is_dir():
                shutil.copytree(EVAL_CREATOR_DIR, eval_creator_dst)
            code, stdout, stderr = run_agent(
                generator,
                prompt,
                workspace,
                write=True,
                timeout=args.timeout,
                model=resolve_generator_model(plan),
                agent="build",
            )
            generated_path = workspace / evals_rel
            if code != 0 or not generated_path.is_file():
                detail = "\n".join(part for part in (stderr.strip(), stdout.strip()) if part)[-500:]
                reason = detail or f"agent exited with code {code} and did not write {evals_rel}"
                raise WorkflowError(f"could not generate routing evals: {reason}")
            cases = load_cases(generated_path, inventory)
            if append_mode and evals_path.exists():
                added, skipped = append_proposed_cases(evals_path, generated_path, inventory)
                reporter.info(
                    f"Appended {added} proposed case(s) to {evals_path} ({skipped} duplicate(s) skipped)"
                )
                return 0
            if eval_set == "fresh":
                mark_cases_proposed(generated_path)
            generated_contents = generated_path.read_bytes()
        evals_path.parent.mkdir(parents=True, exist_ok=True)
        evals_path.write_bytes(generated_contents)
    except OSError as error:
        raise WorkflowError(f"could not save generated routing evals: {error}") from error

    reporter.info(f"Generated {len(cases)} routing case(s) in {evals_path}")
    reporter.info(
        f'Edit the cases if needed, then run: awd-builder evals run "{target}" --harness <harness>'
    )
    return 0


def _run_outcomes_suite(target, args, eval_harness, *, model=None):
    reporter = get_reporter()
    outcomes_path = (target / getattr(args, "outcomes", OUTCOME_EVAL_FILE)).resolve()
    cases = load_outcome_cases(outcomes_path)
    if args.only:
        cases = [c for c in cases if c["id"] in args.only]
        if not cases:
            raise WorkflowError(f"no outcome case matches --only {', '.join(args.only)}")
    reporter.info(f"\nRunning {len(cases)} outcome/gate case(s) in {target}\n")
    results = execute_outcome_cases(
        target, cases, harness=eval_harness, timeout=args.timeout, dry_run=args.dry_run, model=model
    )
    if not args.dry_run:
        report_rel = default_harness_outcomes_path(eval_harness)
        report_path = save_outcome_report(target / report_rel, results, model=model)
        passed = sum(1 for r in results if r["passed"])
        reporter.info(f"\n{passed}/{len(results)} outcome/gate cases passed")
        reporter.info(f"outcome results saved to {report_path}")
    return 1 if any(not r["passed"] for r in results) else 0


def run(args):
    """Run routing and/or outcome evals against one or more selected harnesses."""
    reporter = get_reporter()
    suite = getattr(args, "suite", "routing")
    eval_set = getattr(args, "eval_set", "frozen") or "frozen"
    trials = getattr(args, "trials", 1)
    threshold = getattr(args, "threshold", DEFAULT_EVAL_THRESHOLD)
    critical_threshold = getattr(args, "critical_threshold", DEFAULT_EVAL_CRITICAL_THRESHOLD)
    _validate_run_thresholds(trials, threshold, critical_threshold)

    target = Path(args.path).resolve()
    plan_path = (target / args.plan).resolve()
    plan = load_plan(plan_path)
    harnesses = _resolve_requested_harnesses(plan, args)

    output_override = getattr(args, "output", None)
    summary_override = getattr(args, "summary", None)
    model = getattr(args, "model", None)
    if len(harnesses) > 1 and (output_override or summary_override):
        raise WorkflowError(
            "--output and --summary cannot be combined with multiple harnesses; "
            "omit them to write per-harness files under evals/results/"
        )
    if len(harnesses) > 1 and model:
        raise WorkflowError(
            "--model cannot be combined with multiple harnesses; "
            "run each harness separately when specifying --model"
        )

    if suite == "outcomes":
        exit_code = 0
        for eval_harness in harnesses:
            code = _run_outcomes_suite(target, args, eval_harness, model=model)
            if code != 0:
                exit_code = 1
        return exit_code

    evals_rel = resolve_eval_set_path(eval_set, getattr(args, "evals", None))
    evals_path = (target / evals_rel).resolve()

    ensure_canonical_layout(target)
    inventory = load_canonical_components(target, plan)
    component_snapshot = snapshot_components(target, inventory)
    try:
        evals_digest = hashlib.sha256(evals_path.read_bytes()).hexdigest()
    except OSError as error:
        raise WorkflowError(f"could not snapshot eval cases {evals_path}: {error}") from error
    cases = load_cases(evals_path, inventory)
    if args.only:
        cases = [case for case in cases if case["id"] in args.only]
        if not cases:
            raise WorkflowError(f"no case matches --only {', '.join(args.only)}")

    if args.dry_run:
        catalog = format_component_catalog(inventory)
        for case in cases:
            reporter.info(f"== {case['id']} (expected {case['expected']})")
            reporter.info(ROUTING_PROMPT.format(prompt=case["prompt"], catalog=catalog))
        return 0

    exclusions = workflow_eval_exclusions(plan)
    catalog = format_component_catalog(inventory)
    fallback_aliases = fallback_route_aliases(inventory)

    any_gate_failed = False
    saved_runs = []

    for eval_harness in harnesses:
        output_arg = output_override or default_harness_results_path(eval_harness, eval_set)
        summary_arg = summary_override or default_harness_summary_path(eval_harness, eval_set)
        output_path = (target / output_arg).resolve()
        summary_path = (target / summary_arg).resolve()
        if output_path in (plan_path, evals_path):
            raise WorkflowError(
                "the results output must not overwrite the workflow plan or eval cases"
            )
        if summary_path in (plan_path, evals_path, output_path):
            raise WorkflowError(
                "the summary output must not overwrite the workflow plan, eval cases, or results JSON"
            )

        validate_eval_harness_installed(eval_harness)
        trial_note = f", {trials} trials each" if trials > 1 else ""
        reporter.info(
            f"Running {len(cases)} routing case(s) [{eval_set}{trial_note}] for '{plan['name']}' "
            f"against {eval_harness} workflow in {target}\n"
        )
        if exclusions:
            reporter.info(f"Excluded routes: {', '.join(exclusions)}")
            reporter.info("Running against a filtered temporary copy of the workflow.")
        try:
            with eval_runtime_workspace(target, plan, eval_harness) as runtime_target:
                failed, results = execute_routing_cases(
                    eval_harness,
                    cases,
                    catalog,
                    fallback_aliases,
                    runtime_target,
                    args.timeout,
                    trials=trials,
                    threshold=threshold,
                    critical_threshold=critical_threshold,
                    model=model,
                )
        except (WorkflowError, OSError) as error:
            raise WorkflowError(f"could not prepare filtered eval workspace: {error}") from error

        total = len(cases)
        reporter.info(f"\n{total - len(failed)}/{total} passed")
        payload = save_results(
            output_path,
            plan,
            evals_rel,
            results,
            eval_harness=eval_harness,
            eval_model=model,
            inventory=inventory,
            target=target,
            component_snapshot=component_snapshot,
            evals_sha256=evals_digest,
            eval_set=eval_set,
            trials=trials,
            threshold=threshold,
            critical_threshold=critical_threshold,
        )
        saved_runs.append({"path": output_path, "payload": payload})

        analysis = None
        analysis_error = None
        skip_analysis = getattr(args, "no_analysis", False) or eval_set == "holdout"
        if failed and not skip_analysis:
            reporter.info("Analyzing failed cases...")
            analysis, analysis_error = analyze_in_isolation(
                target, plan, evals_path, output_path, payload, inventory, args.timeout
            )
            if analysis_error:
                reporter.warn(f"failure analysis unavailable: {analysis_error}")

        save_summary(
            summary_path,
            payload,
            analysis=analysis,
            analysis_error=analysis_error,
            context_note=(
                "Exploratory fresh set run: failures are advisory findings and do not fail the gate."
                if eval_set == "fresh" and failed
                else None
            ),
        )
        reporter.info(f"results saved to {output_path}")
        reporter.info(f"summary saved to {summary_path}")

        outcome_code = 0
        if suite == "all":
            outcome_code = _run_outcomes_suite(target, args, eval_harness, model=model)
        if failed:
            reporter.info(f"failed: {', '.join(failed)}")
            if eval_set != "fresh":
                any_gate_failed = True
        if outcome_code != 0:
            any_gate_failed = True

    if len(harnesses) > 1 and saved_runs:
        matrix = build_comparison_matrix(
            target,
            saved_runs,
            eval_set=eval_set,
            evals_sha256=evals_digest,
            current_components=component_snapshot,
        )
        comp_path = (target / default_comparison_path(eval_set)).resolve()
        write_comparison_report(comp_path, matrix)
        reporter.info(f"comparison saved to {comp_path}")

    return 1 if any_gate_failed else 0


def promote(args):
    """Promote reviewed cases from fresh evals into frozen evals."""
    reporter = get_reporter()
    target = Path(args.path).resolve()
    plan_path = (target / getattr(args, "plan", PLAN_FILE)).resolve()
    from_path = (target / getattr(args, "source", FRESH_EVAL_FILE)).resolve()
    to_path = (target / getattr(args, "destination", EVAL_FILE)).resolve()
    dry_run = bool(getattr(args, "dry_run", False))

    plan = load_plan(plan_path)
    ensure_canonical_layout(target)
    inventory = load_canonical_components(target, plan)
    promoted = promote_cases(from_path, to_path, list(args.ids), inventory, dry_run=dry_run)
    action = "Would promote" if dry_run else "Promoted"
    reporter.info(
        f"{action} {len(promoted)} case(s) into {to_path}: "
        f"{', '.join(str(item.get('id')) for item in promoted)}"
    )
    return 0
