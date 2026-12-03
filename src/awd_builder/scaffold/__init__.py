"""Workflow and application scaffolding."""

import sys
from pathlib import Path

from ..core.constants import PLAN_FILE, PLAN_TEMPLATE
from ..core.errors import WorkflowError
from ..core.fs import write_template
from ..plan.exclusions import workflow_generator, workflow_harnesses
from ..plan.loader import load_plan
from .memory import copy_missing_files, ensure_gitignore, install_memory_files
from .prompts import AGENT_FORMAT_HINTS, MEMORY_AGENT_POLICY, build_prompt, item_path, print_step
from .workflow import AGENT_TIMEOUT, EXTERNAL_SKILLS, scaffold


def run_init(args):
    target = Path(args.path).resolve()
    try:
        dest = write_template(PLAN_TEMPLATE, target, PLAN_FILE, args.force)
    except WorkflowError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(f"Wrote {dest}")
    print(f'Edit it, then run: awd-builder scaffold run "{target}"')
    return 0


def run(args):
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
    parser = subparsers.add_parser("scaffold", help="create an agentic workflow from a plan file")
    actions = parser.add_subparsers(dest="action", required=True, metavar="action")

    init = actions.add_parser("init", help=f"write a {PLAN_FILE} template into a project")
    init.add_argument("path", nargs="?", default=".", help="project folder (default: current folder)")
    init.add_argument("--force", action="store_true", help="overwrite an existing plan")
    init.set_defaults(func=run_init)

    run_parser = actions.add_parser("run", help="scaffold the workflow described in the plan")
    run_parser.add_argument("path", nargs="?", default=".", help="project folder (default: current folder)")
    run_parser.add_argument("--plan", default=PLAN_FILE, help=f"plan file, relative to the project folder (default: {PLAN_FILE})")
    run_parser.add_argument("--dry-run", action="store_true", help="print what would happen, including prompts, and change nothing")
    run_parser.set_defaults(func=run)


__all__ = [
    "AGENT_FORMAT_HINTS",
    "AGENT_TIMEOUT",
    "EXTERNAL_SKILLS",
    "MEMORY_AGENT_POLICY",
    "build_prompt",
    "copy_missing_files",
    "ensure_gitignore",
    "install_memory_files",
    "item_path",
    "print_step",
    "register",
    "run",
    "run_init",
    "scaffold",
]
