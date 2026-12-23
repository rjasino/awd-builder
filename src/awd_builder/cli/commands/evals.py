"""CLI subcommand: awd-builder evals."""

from ... import evals as evals_pkg
from ...core.constants import EVAL_FILE, EVAL_HARNESS_NAMES, EVAL_SUITES, OUTCOME_EVAL_FILE, PLAN_FILE
from ...evals.components import DEFAULT_RESULTS_FILE
from ...evals.report import DEFAULT_SUMMARY_FILE
from ...evals.runner import DEFAULT_TIMEOUT


def _run_init(args):
    return evals_pkg.init(args)


def _run_evals(args):
    return evals_pkg.run(args)


def _run_diagnose(args):
    return evals_pkg.diagnose(args)


def register(subparsers):
    """Register the `evals` subcommand and its actions."""
    parser = subparsers.add_parser("evals", help="generate and run workflow routing evals")
    actions = parser.add_subparsers(dest="action", required=True, metavar="action")

    init_parser = actions.add_parser("init", help="generate routing eval cases for the workflow")
    init_parser.add_argument("path", nargs="?", default=".", help="project folder (default: current folder)")
    init_parser.add_argument(
        "--plan", default=PLAN_FILE, help=f"plan file, relative to the project folder (default: {PLAN_FILE})"
    )
    init_parser.add_argument("--force", action="store_true", help="overwrite an existing eval file")
    init_parser.add_argument(
        "--timeout", type=int, default=DEFAULT_TIMEOUT, help="seconds allowed for generation (default: %(default)s)"
    )
    init_parser.add_argument(
        "--dry-run", action="store_true", help="print the generation prompt without calling the agent"
    )
    init_parser.set_defaults(func=_run_init)

    run_parser = actions.add_parser("run", help="run the routing evals against the workflow")
    run_parser.add_argument("path", nargs="?", default=".", help="project folder (default: current folder)")
    run_parser.add_argument(
        "--plan", default=PLAN_FILE, help=f"plan file, relative to the project folder (default: {PLAN_FILE})"
    )
    run_parser.add_argument(
        "--evals", default=EVAL_FILE, help=f"eval file, relative to the project folder (default: {EVAL_FILE})"
    )
    run_parser.add_argument(
        "--suite",
        choices=EVAL_SUITES,
        default="routing",
        help="eval suite to run: routing, outcomes, or all (default: %(default)s)",
    )
    run_parser.add_argument(
        "--outcomes",
        default=OUTCOME_EVAL_FILE,
        help=f"outcome eval file, relative to the project folder (default: {OUTCOME_EVAL_FILE})",
    )
    run_parser.add_argument(
        "--harness",
        choices=EVAL_HARNESS_NAMES,
        required=True,
        help="selected workflow harness to evaluate",
    )
    run_parser.add_argument(
        "--only", action="append", default=[], metavar="ID", help="run only this case id (repeatable)"
    )
    run_parser.add_argument(
        "--timeout", type=int, default=DEFAULT_TIMEOUT, help="seconds per case (default: %(default)s)"
    )
    run_parser.add_argument(
        "--output",
        default=DEFAULT_RESULTS_FILE,
        help=f"results JSON path, relative to the project (default: {DEFAULT_RESULTS_FILE})",
    )
    run_parser.add_argument(
        "--summary",
        default=DEFAULT_SUMMARY_FILE,
        help=f"results summary Markdown path, relative to the project (default: {DEFAULT_SUMMARY_FILE})",
    )
    run_parser.add_argument(
        "--no-analysis", action="store_true", help="skip generator-based failure analysis in the Markdown summary"
    )
    run_parser.add_argument(
        "--dry-run", action="store_true", help="print the routing prompts without calling the agent"
    )
    run_parser.set_defaults(func=_run_evals)

    diagnose_parser = actions.add_parser("diagnose", help="analyze failed cases from a saved routing eval run")
    diagnose_parser.add_argument("path", nargs="?", default=".", help="project folder (default: current folder)")
    diagnose_parser.add_argument(
        "--plan", default=PLAN_FILE, help=f"plan file, relative to the project folder (default: {PLAN_FILE})"
    )
    diagnose_parser.add_argument(
        "--evals", default=EVAL_FILE, help=f"eval file, relative to the project folder (default: {EVAL_FILE})"
    )
    diagnose_parser.add_argument(
        "--results", default=DEFAULT_RESULTS_FILE, help=f"results JSON path (default: {DEFAULT_RESULTS_FILE})"
    )
    diagnose_parser.add_argument(
        "--summary", default=DEFAULT_SUMMARY_FILE, help=f"summary Markdown path (default: {DEFAULT_SUMMARY_FILE})"
    )
    diagnose_parser.add_argument(
        "--timeout", type=int, default=DEFAULT_TIMEOUT, help="seconds allowed for analysis (default: %(default)s)"
    )
    diagnose_parser.set_defaults(func=_run_diagnose)
