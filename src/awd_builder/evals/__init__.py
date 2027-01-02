"""Workflow routing evals."""

from ..core.constants import EVAL_FILE, EVAL_HARNESS_NAMES, PLAN_FILE
from .analysis import analyze_in_isolation, build_analysis_prompt
from .cases import EXPECTED_PATTERN, ROUTE_PATTERN, load_cases, parse_route
from .compare import compare
from .components import (
    DEFAULT_RESULTS_FILE,
    component_drift,
    format_component_catalog,
    format_eval_exclusions,
    load_canonical_components,
    snapshot_components,
)
from .diagnose import diagnose
from .report import DEFAULT_SUMMARY_FILE, save_results, save_summary
from .runner import (
    DEFAULT_TIMEOUT,
    ROUTING_PROMPT,
    eval_runtime_workspace,
    resolve_eval_harness,
    run_eval_harness,
)
from .workflows import EVAL_CREATION_PROMPT, init, promote, run


def register(subparsers):
    parser = subparsers.add_parser(
        "evals", help="generate and run workflow routing evals"
    )
    actions = parser.add_subparsers(dest="action", required=True, metavar="action")

    init_parser = actions.add_parser(
        "init", help="generate routing eval cases for the workflow"
    )
    init_parser.add_argument(
        "path", nargs="?", default=".", help="project folder (default: current folder)"
    )
    init_parser.add_argument(
        "--plan",
        default=PLAN_FILE,
        help=f"plan file, relative to the project folder (default: {PLAN_FILE})",
    )
    init_parser.add_argument(
        "--force", action="store_true", help="overwrite an existing eval file"
    )
    init_parser.add_argument(
        "--timeout",
        type=int,
        default=DEFAULT_TIMEOUT,
        help="seconds allowed for generation (default: %(default)s)",
    )
    init_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="print the generation prompt without calling the agent",
    )
    init_parser.set_defaults(func=init)

    run_parser = actions.add_parser(
        "run", help="run the routing evals against the workflow"
    )
    run_parser.add_argument(
        "path", nargs="?", default=".", help="project folder (default: current folder)"
    )
    run_parser.add_argument(
        "--plan",
        default=PLAN_FILE,
        help=f"plan file, relative to the project folder (default: {PLAN_FILE})",
    )
    run_parser.add_argument(
        "--evals",
        default=EVAL_FILE,
        help=f"eval file, relative to the project folder (default: {EVAL_FILE})",
    )
    run_parser.add_argument(
        "--harness",
        choices=EVAL_HARNESS_NAMES,
        required=True,
        help="selected workflow harness to evaluate",
    )
    run_parser.add_argument(
        "--only",
        action="append",
        default=[],
        metavar="ID",
        help="run only this case id (repeatable)",
    )
    run_parser.add_argument(
        "--timeout",
        type=int,
        default=DEFAULT_TIMEOUT,
        help="seconds per case (default: %(default)s)",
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
        "--no-analysis",
        action="store_true",
        help="skip generator-based failure analysis in the Markdown summary",
    )
    run_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="print the routing prompts without calling the agent",
    )
    run_parser.set_defaults(func=run)

    diagnose_parser = actions.add_parser(
        "diagnose", help="analyze failed cases from a saved routing eval run"
    )
    diagnose_parser.add_argument(
        "path", nargs="?", default=".", help="project folder (default: current folder)"
    )
    diagnose_parser.add_argument(
        "--plan",
        default=PLAN_FILE,
        help=f"plan file, relative to the project folder (default: {PLAN_FILE})",
    )
    diagnose_parser.add_argument(
        "--evals",
        default=EVAL_FILE,
        help=f"eval file, relative to the project folder (default: {EVAL_FILE})",
    )
    diagnose_parser.add_argument(
        "--results",
        default=DEFAULT_RESULTS_FILE,
        help=f"results JSON path (default: {DEFAULT_RESULTS_FILE})",
    )
    diagnose_parser.add_argument(
        "--summary",
        default=DEFAULT_SUMMARY_FILE,
        help=f"summary Markdown path (default: {DEFAULT_SUMMARY_FILE})",
    )
    diagnose_parser.add_argument(
        "--timeout",
        type=int,
        default=DEFAULT_TIMEOUT,
        help="seconds allowed for analysis (default: %(default)s)",
    )
    diagnose_parser.set_defaults(func=diagnose)


__all__ = [
    "DEFAULT_RESULTS_FILE",
    "DEFAULT_SUMMARY_FILE",
    "DEFAULT_TIMEOUT",
    "EVAL_CREATION_PROMPT",
    "EXPECTED_PATTERN",
    "ROUTE_PATTERN",
    "ROUTING_PROMPT",
    "analyze_in_isolation",
    "build_analysis_prompt",
    "compare",
    "component_drift",
    "diagnose",
    "eval_runtime_workspace",
    "format_component_catalog",
    "format_eval_exclusions",
    "init",
    "load_canonical_components",
    "load_cases",
    "parse_route",
    "promote",
    "register",
    "resolve_eval_harness",
    "run",
    "run_eval_harness",
    "save_results",
    "save_summary",
    "snapshot_components",
]
