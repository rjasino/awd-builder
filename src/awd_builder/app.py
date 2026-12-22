"""Backward-compatible re-export shim for awd_builder.app.

Deprecated: import from awd_builder.scaffold.app instead.
"""

import sys
from pathlib import Path

from .core.constants import APP_PLAN_FILE, APP_PLAN_TEMPLATE
from .core.errors import WorkflowError
from .core.fs import write_template
from .scaffold.app import (
    INTEGRATION_ROW,
    SPECKIT_EXTENSIONS,
    SPECKIT_PACKAGE,
    UV_BIN_DIR,
    UV_INSTALL_COMMAND,
    add_to_path,
    app_harnesses,
    app_integration_keys,
    check_integration,
    create_folders,
    ensure_tools,
    json_output,
    load_app_plan,
    run_speckit,
    setup_speckit,
    supported_integrations,
    validate_app_plan,
)
from .scaffold.app import scaffold_app as scaffold


def run_init(args):
    target = Path(args.path).resolve()
    try:
        dest = write_template(APP_PLAN_TEMPLATE, target, APP_PLAN_FILE, args.force)
    except WorkflowError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(f"Wrote {dest}")
    print(f'Edit it, then run: awd-builder app run "{target}"')
    return 0


def run(args):
    target = Path(args.path).resolve()
    try:
        plan = load_app_plan(target / args.plan)
        integrations = app_integration_keys(plan)
        print(f"Scaffolding application '{plan['name']}' with Spec Kit ({', '.join(integrations)}) in {target}")
        if args.dry_run:
            print("(dry run: nothing will be changed)")
        scaffold(plan, target, args.dry_run)
    except WorkflowError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    destinations = app_harnesses(plan) or app_integration_keys(plan)
    destination_note = f" in {', '.join(destinations)}" if destinations else ""
    print(f"\nDone. Open {target}{destination_note} and start with the Spec Kit constitution step.")
    return 0


def register(subparsers):
    parser = subparsers.add_parser("app", help="scaffold an application project with GitHub Spec Kit")
    actions = parser.add_subparsers(dest="action", required=True, metavar="action")

    init = actions.add_parser("init", help=f"write an {APP_PLAN_FILE} template into a project")
    init.add_argument("path", nargs="?", default=".", help="project folder (default: current folder)")
    init.add_argument("--force", action="store_true", help="overwrite an existing plan")
    init.set_defaults(func=run_init)

    run_parser = actions.add_parser("run", help="scaffold the application project from the plan")
    run_parser.add_argument("path", nargs="?", default=".", help="project folder (default: current folder)")
    run_parser.add_argument("--plan", default=APP_PLAN_FILE, help=f"plan file, relative to the project folder (default: {APP_PLAN_FILE})")
    run_parser.add_argument("--dry-run", action="store_true", help="print what would happen and change nothing")
    run_parser.set_defaults(func=run)


__all__ = [
    "INTEGRATION_ROW",
    "SPECKIT_EXTENSIONS",
    "SPECKIT_PACKAGE",
    "UV_BIN_DIR",
    "UV_INSTALL_COMMAND",
    "add_to_path",
    "app_harnesses",
    "app_integration_keys",
    "check_integration",
    "create_folders",
    "ensure_tools",
    "json_output",
    "load_app_plan",
    "register",
    "run",
    "run_init",
    "run_speckit",
    "scaffold",
    "setup_speckit",
    "supported_integrations",
    "validate_app_plan",
]
