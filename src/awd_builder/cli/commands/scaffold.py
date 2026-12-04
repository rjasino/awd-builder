"""CLI subcommand: awd-builder scaffold."""

import sys
from pathlib import Path

from ...core.constants import GENERATOR_NAMES, PLAN_FILE, PLAN_PRESETS
from ...core.errors import WorkflowError
from ...core.fs import write_template
from ...plan.exclusions import workflow_generator, workflow_harnesses
from ...plan.loader import load_plan
from ...scaffold.interview import collect_interview_answers, run_interview
from ...scaffold.workflow import scaffold


def run_init(args):
    """Handle `awd-builder scaffold init`."""
    target = Path(args.path).resolve()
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
            sop_file=args.sop_file,
            target=target,
            default_name=target.name or "my-workflow",
        )
        dest = run_interview(
            target,
            answers=answers,
            dry_run=args.dry_run,
            force=args.force,
            approve=args.approve,
            interactive_review=bool(args.sop_file and not args.approve),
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
    print(f'Review it, then run: awd-builder scaffold run "{target}"')
    return 0


def run(args):
    """Handle `awd-builder scaffold run`."""
    target = Path(args.path).resolve()
    try:
        plan = load_plan(target / args.plan)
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


def register(subparsers):
    """Register the `scaffold` subcommand."""
    parser = subparsers.add_parser("scaffold", help="create an agentic workflow from a plan file")
    actions = parser.add_subparsers(dest="action", required=True, metavar="action")

    init = actions.add_parser("init", help=f"write a {PLAN_FILE} template into a project")
    init.add_argument("path", nargs="?", default=".", help="project folder (default: current folder)")
    init.add_argument(
        "--template",
        choices=tuple(PLAN_PRESETS),
        default="general",
        help="starter template preset (default: general)",
    )
    init.add_argument("--force", action="store_true", help="overwrite an existing plan")
    init.set_defaults(func=run_init)

    interview = actions.add_parser("interview", help=f"answer plain-language questions to generate {PLAN_FILE}")
    interview.add_argument("path", nargs="?", default=".", help="project folder (default: current folder)")
    interview.add_argument("--name", help="kebab-case workflow name")
    interview.add_argument("--goal", help="plain-language workflow description and trigger")
    interview.add_argument("--steps", help="main workflow steps (inputs -> decisions -> outputs)")
    interview.add_argument("--rules", help="fixed rules that must never vary")
    interview.add_argument("--approvals", help="actions that require human approval")
    interview.add_argument("--generator", help=f"generator CLI ({', '.join(GENERATOR_NAMES)})")
    interview.add_argument("--harnesses", help="comma-separated target harnesses")
    interview.add_argument("--model", help="generator model")
    interview.add_argument("--sop-file", help="path to a plain-language SOP file to analyze")
    interview.add_argument("--approve", action="store_true", help="mark the reviewed SOP blueprint as approved")
    interview.add_argument("--force", action="store_true", help="overwrite an existing plan")
    interview.add_argument("--dry-run", action="store_true", help="print the generated prompt and change nothing")
    interview.set_defaults(func=run_interview_cmd)

    run_parser = actions.add_parser("run", help="scaffold the workflow described in the plan")
    run_parser.add_argument("path", nargs="?", default=".", help="project folder (default: current folder)")
    run_parser.add_argument("--plan", default=PLAN_FILE, help=f"plan file, relative to the project folder (default: {PLAN_FILE})")
    run_parser.add_argument("--dry-run", action="store_true", help="print what would happen, including prompts, and change nothing")
    run_parser.set_defaults(func=run)
