"""Command-line entry point: awd-builder <command>."""

import argparse
import sys

from .. import __version__
from ..core.errors import WorkflowError
from .commands import app, blueprint, enhance, evals, overrides, runs, scaffold, switch, sync


def build_parser():
    """Build the top-level awd-builder argparse parser."""
    parser = argparse.ArgumentParser(
        prog="awd-builder",
        description=(
            "Scaffold and enhance canonical agent workflows with Claude Code, OpenCode, Codex, or Antigravity, "
            "then sync them to supported workflow harnesses; run routing evals and scaffold Spec Kit applications."
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True, metavar="command")

    scaffold.register(subparsers)
    blueprint.register(subparsers)
    app.register(subparsers)
    enhance.register(subparsers)
    evals.register(subparsers)
    sync.register(subparsers)
    switch.register(subparsers)
    overrides.register(subparsers)
    runs.register(subparsers)
    return parser


def main(argv=None):
    """Parse CLI arguments and dispatch to the selected subcommand."""
    argv = list(sys.argv[1:] if argv is None else argv)
    # Keep the original `evals <project>` runner invocation working after
    # introducing `evals init` and `evals run` subcommands.
    if argv and argv[0] == "evals" and (
        len(argv) == 1 or argv[1] not in {"init", "run", "diagnose", "compare", "promote", "-h", "--help"}
    ):
        argv.insert(1, "run")
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (WorkflowError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
