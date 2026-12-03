"""High-level eval workflows: init, run, and diagnose."""

import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

from ..core.constants import (
    CANONICAL_AGENTS,
    CANONICAL_COMMANDS,
    CANONICAL_SKILLS,
    EVAL_CREATOR_DIR,
    EVAL_FILE,
    GENERATOR_NAMES,
    OUTCOME_EVAL_FILE,
    PLAN_FILE,
    TOOLS,
)
from ..core.errors import WorkflowError
from ..core.process import run_agent, validate_eval_harness_installed
from ..plan.exclusions import workflow_eval_exclusions, workflow_generator, workflow_harnesses
from ..plan.loader import load_plan
from ..sync.engine import ensure_canonical_layout
from .analysis import analyze_in_isolation
from .cases import fallback_route_aliases, load_cases
from .outcomes import execute_outcome_cases, load_outcome_cases, save_outcome_report
from .components import (
    DEFAULT_RESULTS_FILE,
    component_drift,
    format_component_catalog,
    format_eval_exclusions,
    load_canonical_components,
    populate_eval_workspace,
    snapshot_components,
)
from .report import DEFAULT_SUMMARY_FILE, save_results, save_summary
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


def init(args):
    """Generate routing eval cases for a workflow."""
    target = Path(args.path).resolve()
    plan_path = (target / args.plan).resolve()
    evals_path = (target / EVAL_FILE).resolve()
    try:
        plan = load_plan(plan_path)
        ensure_canonical_layout(target)
        inventory = load_canonical_components(target, plan)
        if evals_path.exists() and not args.force:
            raise WorkflowError(f"{evals_path} already exists (use --force to overwrite)")
    except WorkflowError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    generator = workflow_generator(plan)
    eval_creator_rel = f"{TOOLS[generator]['skills_dir']}/eval-creator/SKILL.md"
    prompt = EVAL_CREATION_PROMPT.format(
        plan=PLAN_FILE,
        evals=EVAL_FILE,
        agents=CANONICAL_AGENTS.as_posix(),
        skills=CANONICAL_SKILLS.as_posix(),
        commands=CANONICAL_COMMANDS.as_posix(),
        skill=eval_creator_rel,
        catalog=format_component_catalog(inventory),
        exclusions=format_eval_exclusions(plan),
    )
    if args.dry_run:
        print(f"Would generate routing evals for '{plan['name']}' with {generator} in {target}")
        print("(dry run: no agent call or files changed)")
        print("\n== Prompt ==")
        print(prompt)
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
                model=plan.get("model"),
                agent="build",
            )
            generated_path = workspace / EVAL_FILE
            if code != 0 or not generated_path.is_file():
                detail = "\n".join(part for part in (stderr.strip(), stdout.strip()) if part)[-500:]
                reason = detail or f"agent exited with code {code} and did not write {EVAL_FILE}"
                raise WorkflowError(f"could not generate routing evals: {reason}")
            cases = load_cases(generated_path, inventory)
            generated_contents = generated_path.read_bytes()
        evals_path.parent.mkdir(parents=True, exist_ok=True)
        evals_path.write_bytes(generated_contents)
    except WorkflowError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    except OSError as error:
        print(f"error: could not save generated routing evals: {error}", file=sys.stderr)
        return 2

    print(f"Generated {len(cases)} routing case(s) in {evals_path}")
    print(
        f'Edit the cases if needed, then run: awd-builder evals run "{target}" --harness <harness>'
    )
    return 0


def _run_outcomes_suite(target, args, eval_harness):
    outcomes_path = (target / getattr(args, "outcomes", OUTCOME_EVAL_FILE)).resolve()
    cases = load_outcome_cases(outcomes_path)
    if args.only:
        cases = [c for c in cases if c["id"] in args.only]
        if not cases:
            raise WorkflowError(f"no outcome case matches --only {', '.join(args.only)}")
    print(f"\nRunning {len(cases)} outcome/gate case(s) in {target}\n")
    results = execute_outcome_cases(
        target, cases, harness=eval_harness, timeout=args.timeout, dry_run=args.dry_run
    )
    if not args.dry_run:
        report_path = save_outcome_report(target / "evals/outcome-results.json", results)
        passed = sum(1 for r in results if r["passed"])
        print(f"\n{passed}/{len(results)} outcome/gate cases passed")
        print(f"outcome results saved to {report_path}")
    return 1 if any(not r["passed"] for r in results) else 0


def run(args):
    """Run routing and/or outcome evals against a selected harness."""
    suite = getattr(args, "suite", "routing")
    target = Path(args.path).resolve()
    if suite == "outcomes":
        try:
            plan = load_plan((target / args.plan).resolve())
            eval_harness = resolve_eval_harness(plan, getattr(args, "harness", None))
            return _run_outcomes_suite(target, args, eval_harness)
        except WorkflowError as error:
            print(f"error: {error}", file=sys.stderr)
            return 2

    output_arg = getattr(args, "output", DEFAULT_RESULTS_FILE)
    summary_arg = getattr(args, "summary", DEFAULT_SUMMARY_FILE)
    output_path = (target / output_arg).resolve()
    summary_path = (target / summary_arg).resolve()
    try:
        plan_path = (target / args.plan).resolve()
        evals_path = (target / args.evals).resolve()
        if output_path in (plan_path, evals_path):
            raise WorkflowError("the results output must not overwrite the workflow plan or eval cases")
        if summary_path in (plan_path, evals_path, output_path):
            raise WorkflowError(
                "the summary output must not overwrite the workflow plan, eval cases, or results JSON"
            )
        plan = load_plan(plan_path)
        eval_harness = resolve_eval_harness(plan, getattr(args, "harness", None))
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
    except WorkflowError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    if args.dry_run:
        catalog = format_component_catalog(inventory)
        for case in cases:
            print(f"== {case['id']} (expected {case['expected']})")
            print(ROUTING_PROMPT.format(prompt=case["prompt"], catalog=catalog))
        return 0

    try:
        validate_eval_harness_installed(eval_harness)
    except WorkflowError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    print(
        f"Running {len(cases)} routing case(s) for '{plan['name']}' "
        f"against {eval_harness} workflow in {target}\n"
    )
    exclusions = workflow_eval_exclusions(plan)
    if exclusions:
        print(f"Excluded routes: {', '.join(exclusions)}")
        print("Running against a filtered temporary copy of the workflow.")
    catalog = format_component_catalog(inventory)
    fallback_aliases = fallback_route_aliases(inventory)
    try:
        with eval_runtime_workspace(target, plan, eval_harness) as runtime_target:
            failed, results = execute_routing_cases(
                eval_harness,
                cases,
                catalog,
                fallback_aliases,
                runtime_target,
                args.timeout,
            )
    except (WorkflowError, OSError) as error:
        print(f"error: could not prepare filtered eval workspace: {error}", file=sys.stderr)
        return 2

    total = len(cases)
    print(f"\n{total - len(failed)}/{total} passed")
    try:
        payload = save_results(
            output_path,
            plan,
            args.evals,
            results,
            eval_harness=eval_harness,
            eval_model=None,
            inventory=inventory,
            target=target,
            component_snapshot=component_snapshot,
            evals_sha256=evals_digest,
        )
    except WorkflowError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    analysis = None
    analysis_error = None
    context_note = None
    if failed and not getattr(args, "no_analysis", False):
        print("Analyzing failed cases...")
        analysis, analysis_error = analyze_in_isolation(
            target, plan, evals_path, output_path, payload, inventory, args.timeout
        )
        if analysis_error:
            print(f"warning: failure analysis unavailable: {analysis_error}", file=sys.stderr)

    try:
        save_summary(
            summary_path,
            payload,
            analysis=analysis,
            analysis_error=analysis_error,
            context_note=context_note,
        )
    except WorkflowError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(f"results saved to {output_path}")
    print(f"summary saved to {summary_path}")
    outcome_code = 0
    if suite == "all":
        try:
            outcome_code = _run_outcomes_suite(target, args, eval_harness)
        except WorkflowError as error:
            print(f"error: {error}", file=sys.stderr)
            return 2
    if failed:
        print(f"failed: {', '.join(failed)}")
        return 1
    return outcome_code


def diagnose(args):
    """Analyze failed cases from a saved routing eval run."""
    target = Path(args.path).resolve()
    plan_path = (target / args.plan).resolve()
    evals_path = (target / args.evals).resolve()
    results_path = (target / args.results).resolve()
    summary_path = (target / args.summary).resolve()
    try:
        if summary_path in (plan_path, evals_path, results_path):
            raise WorkflowError("the summary output must not overwrite the plan, eval cases, or results JSON")
        plan = load_plan(plan_path)
        ensure_canonical_layout(target)
        inventory = load_canonical_components(target, plan)
        if not results_path.is_file():
            raise WorkflowError(
                f"results file not found: {results_path}; run `awd-builder evals run --harness <harness>` first"
            )
        try:
            payload = json.loads(results_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            raise WorkflowError(f"could not read eval results {results_path}: {error}") from error
        if not isinstance(payload, dict) or payload.get("format") != "awd-builder-routing-eval-results":
            raise WorkflowError(f"invalid routing eval results file: {results_path}")
        if not isinstance(payload.get("results"), list) or not isinstance(payload.get("summary"), dict):
            raise WorkflowError(f"invalid routing eval results file: {results_path}")
        if payload.get("tool") not in GENERATOR_NAMES:
            raise WorkflowError(f"results file has unsupported generator metadata: {payload.get('tool')!r}")
    except WorkflowError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    try:
        differences = component_drift(target, payload.get("components"), plan)
    except WorkflowError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    context_notes = []
    if differences:
        context_notes.append(
            "Canonical component files differ from the snapshot recorded in results.json; "
            "this diagnosis uses the current files: " + ", ".join(differences)
        )
    if payload.get("eval_exclusions", []) != list(workflow_eval_exclusions(plan)):
        context_notes.append(
            "Workflow eval exclusions changed since this run; diagnosis uses the exclusions in workflow-plan.yaml."
        )
    if (
        payload.get("tool") != workflow_generator(plan)
        or payload.get("generator_model") != plan.get("model")
    ):
        context_notes.append(
            "Generator settings changed since the run; diagnosis uses the generator and model recorded in results.json."
        )
    try:
        current_evals_digest = hashlib.sha256(evals_path.read_bytes()).hexdigest()
        if payload.get("evals_sha256") and payload["evals_sha256"] != current_evals_digest:
            context_notes.append("The routing eval file changed since this results report was created.")
    except OSError as error:
        print(f"error: could not read eval cases {evals_path}: {error}", file=sys.stderr)
        return 2

    failed = payload["summary"].get("failed", 0)
    analysis = None
    analysis_error = None
    if failed:
        diagnosis_plan = {
            "name": payload.get("workflow", plan["name"]),
            "generator": payload.get("tool", workflow_generator(plan)),
            "harnesses": payload.get("harnesses", workflow_harnesses(plan)),
            "model": payload.get("generator_model"),
            "evals": {"exclude": payload.get("eval_exclusions", [])},
        }
        analysis, analysis_error = analyze_in_isolation(
            target,
            diagnosis_plan,
            evals_path,
            results_path,
            payload,
            inventory,
            args.timeout,
            generator=payload.get("tool"),
            model=payload.get("generator_model"),
        )
        if analysis_error:
            print(f"warning: failure analysis unavailable: {analysis_error}", file=sys.stderr)

    try:
        save_summary(
            summary_path,
            payload,
            analysis=analysis,
            analysis_error=analysis_error,
            context_note=" ".join(context_notes) if context_notes else None,
        )
    except WorkflowError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(f"summary saved to {summary_path}")
    if not failed:
        print("all routing cases passed; no failure diagnosis was needed")
    return 0
