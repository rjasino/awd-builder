"""Enhance one canonical workflow file from a Markdown instruction plan."""

import sys
from pathlib import Path

from .lib import (
    CANONICAL_AGENTS,
    CANONICAL_COMMANDS,
    CANONICAL_SKILLS,
    PLAN_FILE,
    WorkflowError,
    load_plan,
    run_agent,
    workflow_generator,
    workflow_harnesses,
)
from .sync import sync_workflow

ENHANCE_TIMEOUT = 900
CANONICAL_ROOTS = (CANONICAL_AGENTS, CANONICAL_SKILLS, CANONICAL_COMMANDS)


def _canonical_target(target, requested):
    candidate = (target / requested).resolve()
    if not candidate.is_file():
        raise WorkflowError(f"canonical file not found: {candidate}")

    for root in CANONICAL_ROOTS:
        canonical_root = (target / root).resolve()
        try:
            relative = candidate.relative_to(canonical_root)
        except ValueError:
            continue
        return candidate, (root / relative).as_posix()

    roots = ", ".join(root.as_posix() for root in CANONICAL_ROOTS)
    raise WorkflowError(f"target file must be under one of the canonical workflow folders: {roots}")


def _build_prompt(target_relative, instructions_path, instructions):
    return (
        "Improve the selected canonical workflow file according to the enhancement plan below.\n"
        f"Edit exactly this existing file: {target_relative}\n"
        "Do not create, modify, or delete any other file. Preserve the file's canonical format "
        "and any required frontmatter. Make the requested improvements directly in this canonical "
        "source; awd-builder will sync it to the configured harnesses afterward.\n\n"
        f"Enhancement plan ({instructions_path}):\n"
        f"{instructions.rstrip()}\n"
    )


def run(args):
    target = Path(args.path).resolve()
    try:
        workflow_plan = load_plan(target / args.workflow_plan)
        generator = workflow_generator(workflow_plan)
        harnesses = workflow_harnesses(workflow_plan)
        canonical_file, canonical_relative = _canonical_target(target, args.file)

        instructions_path = (target / args.instructions).resolve()
        if not instructions_path.is_file():
            raise WorkflowError(f"enhancement plan not found: {instructions_path}")
        try:
            instructions = instructions_path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as error:
            raise WorkflowError(f"could not read enhancement plan {instructions_path}: {error}") from error
        if not instructions.strip():
            raise WorkflowError(f"enhancement plan is empty: {instructions_path}")

        prompt = _build_prompt(canonical_relative, args.instructions, instructions)
        model = workflow_plan.get("model")
        if args.dry_run:
            print(f"Would enhance {canonical_relative} with {generator}")
            print(f"  model: {model or '(generator default)'}")
            print(f"  would sync for: {', '.join(harnesses)}")
            print("\n== Prompt")
            print(prompt)
            return 0

        print(f"Enhancing {canonical_relative} with {generator}...")
        code, stdout, stderr = run_agent(
            generator,
            prompt,
            target,
            write=True,
            timeout=ENHANCE_TIMEOUT,
            model=model,
        )
        if code != 0:
            output = "\n".join(part for part in (stderr.strip(), stdout.strip()) if part)
            reason = output[-800:] or f"exit code {code}"
            raise WorkflowError(f"enhancement failed for {canonical_relative}: {reason}")
        if not canonical_file.is_file():
            raise WorkflowError(f"the generator removed the canonical file: {canonical_relative}")

        print(f"Enhanced {canonical_relative}. Syncing harness outputs...")
        sync_workflow(target, harnesses)
    except (WorkflowError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    return 0


def register(subparsers):
    parser = subparsers.add_parser(
        "enhance",
        help="enhance one canonical workflow file from a Markdown plan, then sync harnesses",
    )
    parser.add_argument("path", nargs="?", default=".", help="project folder (default: current folder)")
    parser.add_argument("--file", required=True, help="canonical file under .agents/agents, .agents/skills, or .agents/commands")
    parser.add_argument("--instructions", required=True, help="Markdown plan describing the requested enhancements")
    parser.add_argument("--workflow-plan", default=PLAN_FILE, help=f"workflow configuration file (default: {PLAN_FILE})")
    parser.add_argument("--dry-run", action="store_true", help="print the enhancement prompt without calling the generator or syncing")
    parser.set_defaults(func=run)
