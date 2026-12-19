"""CLI subcommand: awd-builder scaffold."""

import sys
from pathlib import Path

from ...core.constants import BLUEPRINT_FILE, GENERATOR_NAMES, PLAN_FILE, PLAN_PRESETS, SCRIPT_RUNTIMES
from ...core.errors import WorkflowError
from ...core.fs import write_template
from ...core.harnesses import resolve_active_agents_harness
from ...plan.exclusions import workflow_generator, workflow_harnesses, workflow_sync_exclusions
from ...plan.loader import load_plan, resolve_plan_file
from ...scaffold.blueprint_init import synthesize_workflow_plan
from ...scaffold.interview import collect_interview_answers, run_interview
from ...scaffold.scripts import retrofit_script_runtime
from ...scaffold.workflow import scaffold
from ...sync.engine import sync_workflow


def run_init(args):
    """Handle `awd-builder scaffold init`."""
    target = Path(args.path).resolve()
    from_bp = getattr(args, "from_blueprint", None)
    has_blueprint = bool(from_bp) or (target / BLUEPRINT_FILE).is_file()
    if has_blueprint:
        try:
            dest = synthesize_workflow_plan(
                target,
                blueprint_arg=from_bp,
                dry_run=getattr(args, "dry_run", False),
                force=args.force,
                approve=getattr(args, "approve", False),
            )
        except WorkflowError as error:
            print(f"error: {error}", file=sys.stderr)
            return 2
        if getattr(args, "dry_run", False):
            print("\nDry run complete. No files were changed.")
            return 0
        print(f"Wrote {dest} (from blueprint)")
        print(f'Review it, then run: awd-builder scaffold run "{target}"')
        return 0

    template = PLAN_PRESETS[args.template]
    try:
        dest = write_template(template, target, PLAN_FILE, args.force)
    except WorkflowError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(f"Wrote {dest} (template: {args.template})")
    print(f'Edit it, then run: awd-builder scaffold run "{target}"')
    return 0


def run_interview_cmd(args):
    """Handle `awd-builder scaffold interview`."""
    target = Path(args.path).resolve()
    try:
        answers = collect_interview_answers(
            name=args.name,
            goal=args.goal,
            steps=args.steps,
            rules=args.rules,
            approvals=args.approvals,
            generator=args.generator,
            harnesses=args.harnesses,
            model=args.model,
            sop_files=args.sop_files,
            target=target,
            default_name=target.name or "my-workflow",
        )
        if getattr(args, "blueprint", False):
            print(
                "warning: --blueprint is deprecated; scaffold interview now always writes blueprint.yaml.",
                file=sys.stderr,
            )
        dest = run_interview(
            target,
            answers=answers,
            dry_run=args.dry_run,
            force=args.force,
            approve=args.approve,
            interactive_review=bool(args.sop_files and not args.approve),
            plan_file=BLUEPRINT_FILE,
        )
    except WorkflowError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    if args.dry_run:
        print("\nDry run complete. No files were changed.")
        return 0

    if args.approve:
        print("Blueprint approved.")
    print(f"Wrote {dest}")
    print(f'Review it, then run: awd-builder scaffold init "{target}"')
    return 0


def run(args):
    """Handle `awd-builder scaffold run`."""
    target = Path(args.path).resolve()
    try:
        plan = load_plan(resolve_plan_file(target, args.plan))
        generator = workflow_generator(plan)
        harnesses = workflow_harnesses(plan)
        model_note = f" (generator model: {plan['model']})" if plan.get("model") else ""
        print(f"Scaffolding '{plan['name']}' with {generator}{model_note}; targets: {', '.join(harnesses)} in {target}")
        if args.dry_run:
            print("(dry run: nothing will be changed)")
        scaffold(plan, target, args.dry_run)
    except WorkflowError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    if args.dry_run:
        print("\nDry run complete. No files were changed.")
        return 0

    print("\nDone. Canonical workflow files are under .awd-builder/canonical and synced to the selected harnesses.")
    print("Ask your agent to use the eval-creator skill to create the routing evals,")
    print(f'then run: awd-builder evals run "{target}" --harness <harness>')
    return 0


def run_runtime_cmd(args):
    """Handle `awd-builder scaffold runtime`."""
    target = Path(args.path).resolve()
    try:
        plan_path = resolve_plan_file(target, args.plan)
        plan = load_plan(plan_path)
        summary = retrofit_script_runtime(
            plan,
            target,
            args.runtime,
            script_name=args.script,
            dry_run=args.dry_run,
            plan_path=plan_path,
        )
        if not args.dry_run and summary["migrated"]:
            harnesses = workflow_harnesses(plan)
            exclusions = workflow_sync_exclusions(plan)
            sync_kwargs = {"active_agents_harness": resolve_active_agents_harness(target, harnesses, plan)}
            if exclusions:
                sync_kwargs["exclusions"] = exclusions
            sync_workflow(target, harnesses, **sync_kwargs)
    except (WorkflowError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    if args.dry_run:
        print("\nDry run complete. No files were changed.")
    return 0


def register(subparsers):
    """Register the `scaffold` subcommand."""
    parser = subparsers.add_parser("scaffold", help="create an agentic workflow from a plan file")
    actions = parser.add_subparsers(dest="action", required=True, metavar="action")

    init = actions.add_parser("init", help=f"generate {PLAN_FILE} from {BLUEPRINT_FILE} or a starter template")
    init.add_argument("path", nargs="?", default=".", help="project folder (default: current folder)")
    init.add_argument(
        "--from-blueprint",
        default=None,
        help=f"path to SOP blueprint file relative to project folder (default: {BLUEPRINT_FILE} if present)",
    )
    init.add_argument(
        "--template",
        choices=tuple(PLAN_PRESETS),
        default="general",
        help="starter template preset when no blueprint exists (default: general)",
    )
    init.add_argument("--approve", action="store_true", help="approve blueprint if no open_questions remain")
    init.add_argument("--force", action="store_true", help="overwrite an existing plan")
    init.add_argument("--dry-run", action="store_true", help="print the synthesis prompt and change nothing")
    init.set_defaults(func=run_init)

    interview = actions.add_parser(
        "interview",
        help=f"answer plain-language questions or ingest SOPs to generate {BLUEPRINT_FILE}",
    )
    interview.add_argument("path", nargs="?", default=".", help="project folder (default: current folder)")
    interview.add_argument("--name", help="kebab-case workflow name")
    interview.add_argument("--goal", help="plain-language workflow description and trigger")
    interview.add_argument("--steps", help="main workflow steps (inputs -> decisions -> outputs)")
    interview.add_argument("--rules", help="fixed rules that must never vary")
    interview.add_argument("--approvals", help="actions that require human approval")
    interview.add_argument("--generator", help=f"generator CLI ({', '.join(GENERATOR_NAMES)})")
    interview.add_argument("--harnesses", help="comma-separated target harnesses")
    interview.add_argument("--model", help="generator model")
    interview.add_argument(
        "--sop-file",
        action="append",
        dest="sop_files",
        help="path to a plain-language, .docx, .pdf, or image SOP file (repeatable)",
    )
    interview.add_argument(
        "--blueprint",
        action="store_true",
        help=f"(deprecated no-op; always writes {BLUEPRINT_FILE})",
    )
    interview.add_argument("--approve", action="store_true", help="mark the reviewed SOP blueprint as approved")
    interview.add_argument("--force", action="store_true", help="overwrite an existing plan")
    interview.add_argument("--dry-run", action="store_true", help="print the generated prompt and change nothing")
    interview.set_defaults(func=run_interview_cmd)

    run_parser = actions.add_parser("run", help="scaffold the workflow described in the plan")
    run_parser.add_argument("path", nargs="?", default=".", help="project folder (default: current folder)")
    run_parser.add_argument("--plan", default=None, help=f"plan file, relative to the project folder (default: {PLAN_FILE})")
    run_parser.add_argument("--dry-run", action="store_true", help="print what would happen, including prompts, and change nothing")
    run_parser.set_defaults(func=run)

    runtime_parser = actions.add_parser(
        "runtime",
        help="change script runtime on an already-scaffolded workflow without touching agents, skills, or commands",
    )
    runtime_parser.add_argument("path", nargs="?", default=".", help="project folder (default: current folder)")
    runtime_parser.add_argument(
        "--runtime",
        choices=SCRIPT_RUNTIMES,
        default=None,
        help="target script runtime (python, shell, or node); omit to apply workflow-plan.yaml as-is",
    )
    runtime_parser.add_argument(
        "--script",
        default=None,
        help="retrofit only a single named script instead of the plan-level script_runtime",
    )
    runtime_parser.add_argument("--plan", default=None, help=f"plan file, relative to the project folder (default: {PLAN_FILE})")
    runtime_parser.add_argument("--dry-run", action="store_true", help="print planned script changes without modifying files")
    runtime_parser.set_defaults(func=run_runtime_cmd)
