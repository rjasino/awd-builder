"""CLI subcommand: awd-builder evals."""

from ... import evals as evals_pkg
from ...core.constants import (
    DEFAULT_EVAL_CRITICAL_THRESHOLD,
    DEFAULT_EVAL_THRESHOLD,
    EVAL_FILE,
    EVAL_HARNESS_NAMES,
    EVAL_RESULTS_DIR,
    EVAL_SETS,
    EVAL_SUITES,
    FRESH_EVAL_FILE,
    OUTCOME_EVAL_FILE,
    PLAN_FILE,
)
from ...evals.runner import DEFAULT_TIMEOUT


def _run_init(args):
    return evals_pkg.init(args)


def _run_evals(args):
    return evals_pkg.run(args)


def _run_diagnose(args):
    return evals_pkg.diagnose(args)


def _run_compare(args):
    return evals_pkg.compare(args)


def _run_promote(args):
    return evals_pkg.promote(args)


def register(subparsers):
    """Register the `evals` subcommand and its actions."""
    parser = subparsers.add_parser("evals", help="generate and run workflow routing evals")
    actions = parser.add_subparsers(dest="action", required=True, metavar="action")

    init_parser = actions.add_parser("init", help="generate routing eval cases for the workflow")
    init_parser.add_argument("path", nargs="?", default=".", help="project folder (default: current folder)")
    init_parser.add_argument(
        "--plan", default=PLAN_FILE, help=f"plan file, relative to the project folder (default: {PLAN_FILE})"
    )
    init_parser.add_argument(
        "--set",
        dest="eval_set",
        choices=("frozen", "fresh"),
        default=None,
        help="target eval set: frozen or fresh (default: frozen if missing, else fresh)",
    )
    init_parser.add_argument(
        "--append",
        action="store_true",
        help="append new proposed cases without overwriting existing approved cases",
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
        "--set",
        dest="eval_set",
        choices=EVAL_SETS,
        default="frozen",
        help="eval set to run: frozen, holdout, or fresh (default: %(default)s)",
    )
    run_parser.add_argument(
        "--evals",
        default=None,
        help=f"eval file override, relative to the project folder (default: by --set, e.g. {EVAL_FILE})",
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
    harness_group = run_parser.add_mutually_exclusive_group(required=True)
    harness_group.add_argument(
        "--harness",
        action="append",
        choices=EVAL_HARNESS_NAMES,
        default=None,
        help="workflow harness to evaluate (repeatable)",
    )
    harness_group.add_argument(
        "--all-harnesses",
        action="store_true",
        help="evaluate all eval-capable harnesses configured in workflow-plan.yaml",
    )
    run_parser.add_argument(
        "--model",
        default=None,
        help="model override passed to the evaluated harness CLI (single harness only)",
    )
    run_parser.add_argument(
        "--trials",
        type=int,
        default=1,
        help="independent trials per routing case (default: %(default)s)",
    )
    run_parser.add_argument(
        "--threshold",
        type=float,
        default=DEFAULT_EVAL_THRESHOLD,
        help="minimum pass-rate percentage (0-100) for standard cases (default: %(default)s)",
    )
    run_parser.add_argument(
        "--critical-threshold",
        type=float,
        default=DEFAULT_EVAL_CRITICAL_THRESHOLD,
        help="minimum pass-rate percentage (0-100) for critical cases (default: %(default)s)",
    )
    run_parser.add_argument(
        "--only", action="append", default=[], metavar="ID", help="run only this case id (repeatable)"
    )
    run_parser.add_argument(
        "--timeout", type=int, default=DEFAULT_TIMEOUT, help="seconds per case (default: %(default)s)"
    )
    run_parser.add_argument(
        "--output",
        default=None,
        help=f"results JSON path override, relative to the project (default: {EVAL_RESULTS_DIR}/<harness>.json)",
    )
    run_parser.add_argument(
        "--summary",
        default=None,
        help=f"results summary Markdown path override (default: {EVAL_RESULTS_DIR}/<harness>.md)",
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
        "--set",
        dest="eval_set",
        choices=EVAL_SETS,
        default="frozen",
        help="eval set for per-harness result lookup (default: %(default)s)",
    )
    diagnose_parser.add_argument(
        "--harness",
        choices=EVAL_HARNESS_NAMES,
        default=None,
        help="harness whose saved results should be diagnosed",
    )
    diagnose_parser.add_argument(
        "--evals", default=None, help=f"eval file override, relative to the project folder (default: {EVAL_FILE})"
    )
    diagnose_parser.add_argument(
        "--results", default=None, help="results JSON path override"
    )
    diagnose_parser.add_argument(
        "--summary", default=None, help="summary Markdown path override"
    )
    diagnose_parser.add_argument(
        "--timeout", type=int, default=DEFAULT_TIMEOUT, help="seconds allowed for analysis (default: %(default)s)"
    )
    diagnose_parser.set_defaults(func=_run_diagnose)

    compare_parser = actions.add_parser(
        "compare", help="compare saved routing eval results across harnesses and models"
    )
    compare_parser.add_argument("path", nargs="?", default=".", help="project folder (default: current folder)")
    compare_parser.add_argument(
        "--plan", default=PLAN_FILE, help=f"plan file, relative to the project folder (default: {PLAN_FILE})"
    )
    compare_parser.add_argument(
        "--set",
        dest="eval_set",
        choices=EVAL_SETS,
        default="frozen",
        help="eval set to compare (default: %(default)s)",
    )
    compare_parser.add_argument(
        "--evals", default=None, help="eval file override for staleness check"
    )
    compare_parser.add_argument(
        "--results-dir",
        default=EVAL_RESULTS_DIR,
        help=f"directory containing per-harness results JSONs (default: {EVAL_RESULTS_DIR})",
    )
    compare_parser.add_argument(
        "--output",
        default=None,
        help="optional Markdown file path to write the comparison table",
    )
    compare_parser.add_argument(
        "--json",
        dest="as_json",
        action="store_true",
        help="print the comparison matrix as JSON",
    )
    compare_parser.set_defaults(func=_run_compare)

    promote_parser = actions.add_parser(
        "promote", help="promote reviewed cases from fresh into frozen routing evals"
    )
    promote_parser.add_argument(
        "--path", default=".", help="project folder (default: current folder)"
    )
    promote_parser.add_argument("ids", nargs="+", help="case ID(s) to promote")
    promote_parser.add_argument(
        "--plan", default=PLAN_FILE, help=f"plan file, relative to the project folder (default: {PLAN_FILE})"
    )
    promote_parser.add_argument(
        "--from",
        dest="source",
        default=FRESH_EVAL_FILE,
        help=f"source eval file (default: {FRESH_EVAL_FILE})",
    )
    promote_parser.add_argument(
        "--to",
        dest="destination",
        default=EVAL_FILE,
        help=f"destination eval file (default: {EVAL_FILE})",
    )
    promote_parser.add_argument(
        "--dry-run", action="store_true", help="preview promoted cases without writing"
    )
    promote_parser.set_defaults(func=_run_promote)
