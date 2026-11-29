"""`awd-builder scaffold`: create the workflow described in a plan file."""

import shutil
import sys
from pathlib import Path

from .lib import (
    DEFAULT_EXTERNAL_SKILLS,
    EVAL_CREATOR_DIR,
    MEMORY_COMMAND_FILE,
    MEMORY_DIR,
    MEMORY_FILE,
    MEMORY_GITIGNORE,
    MEMORY_SKILL_DIR,
    MEMORY_SKILL_NAME,
    PLAN_FILE,
    PLAN_TEMPLATE,
    STATE_GITIGNORE,
    TOOLS,
    WorkflowError,
    components,
    ensure_gitignore_rules,
    find_executable,
    is_route_excluded,
    load_plan,
    resolve_active_agents_harness,
    run_agent,
    run_checked,
    workflow_external_skills,
    workflow_generator,
    workflow_harnesses,
    workflow_sync_exclusions,
    write_template,
)
from .sync import CANONICAL_AGENTS, CANONICAL_COMMANDS, CANONICAL_SKILLS, sync_workflow

EXTERNAL_SKILLS = DEFAULT_EXTERNAL_SKILLS
AGENT_FORMAT_HINTS = {
    "canonical": (
        "Use the awd-builder canonical Markdown format: YAML frontmatter with `name` and `description`, "
        "followed by the system prompt as the Markdown body. The sync step creates each selected harness's native format."
    ),
}
AGENT_TIMEOUT = 900
MEMORY_AGENT_POLICY = f"""\
This workflow has private, consent-based memory. Before relevant work, consult the `{MEMORY_SKILL_NAME}` skill and recall only memories relevant to the current request. When a meaningful, potentially reusable preference, decision, convention, or fact is discovered or discussed, ask the user whether it should be saved. Never save anything without explicit approval. Follow the memory skill for every memory operation; do not silently edit the memory store or store credentials/secrets.
"""


def item_path(kind, name, tool):
    if kind == "agent":
        return f"{CANONICAL_AGENTS.as_posix()}/{name}.md"
    if kind == "skill":
        return f"{CANONICAL_SKILLS.as_posix()}/{name}/SKILL.md"
    return f"{CANONICAL_COMMANDS.as_posix()}/{name}.md"


def build_prompt(kind, item, tool_name=None, agent_model=None):
    name = str(item["name"])
    description = str(item["description"]).strip()
    instructions = str(item.get("instructions") or "").strip() or "(none given; derive the details from the description)"
    rel_path = item_path(kind, name, None)
    rules = (
        f"Write exactly one file: {rel_path}\n"
        "Create parent folders as needed. Do not create or change any other file.\n"
        "Work non-interactively: all details are provided above, so do not ask questions. "
        "Make reasonable choices yourself."
    )

    if kind == "agent":
        model_hint = f' Set its `model` frontmatter field to exactly "{agent_model}".' if agent_model else ""
        body = (
            f'Using the skill-creator skill\'s guidance on writing clear, well-scoped instructions, '
            f'create one reusable agent named "{name}".\n\n'
            f"{AGENT_FORMAT_HINTS['canonical']}{model_hint}\n\n"
            "Tell the agent to consult the `workflow-memory` skill when relevant. "
            f"Include this mandatory memory policy in the agent's system prompt:\n{MEMORY_AGENT_POLICY}\n"
        )
    elif kind == "skill":
        body = (
            f'Use the skill-creator skill to create one new skill named "{name}".\n'
            "Skip its interview and its eval, benchmark, and description-optimization loops.\n\n"
        )
    else:
        body = (
            f'Use the command-creator skill to create one canonical workflow command named "/{name}". '
            "Skip its interactive questions and pattern selection, and go straight to writing the file. "
            "Put `name` and `description` in YAML frontmatter and use $ARGUMENTS for any arguments the user passes.\n\n"
        )

    return (
        f"{body}"
        f"Description: {description}\n\n"
        f"Instructions:\n{instructions}\n\n"
        f"{rules}"
    ), rel_path


def print_step(title):
    print(f"\n== {title}")


def ensure_gitignore(target):
    """Ignore private workflow memory and local active harness state."""
    return ensure_gitignore_rules(
        target,
        (
            ("# Private awd-builder workflow memory", MEMORY_GITIGNORE),
            ("# Local awd-builder active harness state", STATE_GITIGNORE),
        ),
    )


def install_memory_files(target, tool, dry_run):
    print_step("Workflow memory")
    canonical_skill_dst = target / CANONICAL_SKILLS / MEMORY_SKILL_NAME
    canonical_command_dst = target / CANONICAL_COMMANDS / "memory.md"
    memory_file = target / MEMORY_FILE
    gitignore = target / ".gitignore"

    if dry_run:
        print(f"  would install canonical memory skill -> {canonical_skill_dst}")
        print(f"  would install canonical /memory command -> {canonical_command_dst}")
        print(f"  would initialize {memory_file} if it does not exist")
        print(f"  would add {MEMORY_GITIGNORE} to {gitignore} if needed")
        return

    if copy_missing_files(MEMORY_SKILL_DIR, canonical_skill_dst):
        print(f"  installed canonical skill in {canonical_skill_dst.relative_to(target)}")
    else:
        print(f"  kept existing {canonical_skill_dst.relative_to(target)}")

    canonical_command_dst.parent.mkdir(parents=True, exist_ok=True)
    if not canonical_command_dst.exists():
        shutil.copyfile(MEMORY_COMMAND_FILE, canonical_command_dst)
        print(f"  installed {canonical_command_dst.relative_to(target)}")
    else:
        print(f"  kept existing {canonical_command_dst.relative_to(target)}")

    memory_file.parent.mkdir(parents=True, exist_ok=True)
    if not memory_file.exists():
        memory_file.write_text('{\n  "version": 1,\n  "memories": []\n}\n', encoding="utf-8")
        print(f"  initialized {MEMORY_FILE}")
    else:
        print(f"  kept existing {MEMORY_FILE}")

    if ensure_gitignore(target):
        print(f"  added {MEMORY_GITIGNORE} to .gitignore")
    else:
        print("  .gitignore already excludes private memory")


def copy_missing_files(source_dir, destination_dir):
    """Copy files that are not already present, preserving user changes."""
    installed = False
    for source in source_dir.rglob("*"):
        if source.is_file():
            destination = destination_dir / source.relative_to(source_dir)
            if not destination.exists():
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, destination)
                installed = True
    return installed


def scaffold(plan, target, dry_run):
    generator = workflow_generator(plan)
    tool = TOOLS[generator]
    harnesses = workflow_harnesses(plan)

    reserved = {
        ("skill", MEMORY_SKILL_NAME): "the built-in workflow memory skill",
        ("command", "memory"): "the built-in workflow memory command",
    }
    for kind, item in components(plan):
        if (kind, item["name"]) in reserved:
            raise WorkflowError(f"{kind} name '{item['name']}' is reserved for {reserved[(kind, item['name'])]}")

    print_step("Folders")

    folders = [
        *(plan.get("folders") or []),
        CANONICAL_AGENTS.as_posix(),
        CANONICAL_COMMANDS.as_posix(),
        CANONICAL_SKILLS.as_posix(),
        tool["agents_dir"],
        tool["commands_dir"],
        tool["skills_dir"],
        MEMORY_DIR,
    ]
    for folder in dict.fromkeys(folders):
        if dry_run:
            print(f"  would create {folder}")
        else:
            (target / folder).mkdir(parents=True, exist_ok=True)
            print(f"  ok {folder}")

    sync_exclusions = workflow_sync_exclusions(plan)
    external_skills = [
        (repo, skill)
        for repo, skill in workflow_external_skills(plan)
        if not is_route_excluded(f"skill/{skill}", sync_exclusions)
    ]
    if external_skills:
        print_step(f"External skills ({', '.join(skill for _, skill in external_skills)})")
        npx = "npx" if dry_run else None
        for repo, skill in external_skills:
            skill_dst = target / tool["skills_dir"] / skill
            if skill_dst.exists():
                print(f"  {'would keep' if dry_run else 'kept'} existing {skill}")
                continue
            if npx is None:
                npx = find_executable("npx")
            args = [npx, "--yes", "skills", "add", repo, "--skill", skill, "-a", tool["skills_agent"], "--copy", "-y"]
            if dry_run:
                print(f"  would run: {' '.join(args)}")
            else:
                run_checked(args, target)
                print(f"  ok {skill}")

    print_step("Local skill: eval-creator")
    eval_dst = target / tool["skills_dir"] / "eval-creator"
    if dry_run:
        print(f"  would copy missing files from {EVAL_CREATOR_DIR} to {eval_dst} (existing files kept)")
    else:
        if copy_missing_files(EVAL_CREATOR_DIR, eval_dst):
            print(f"  installed missing files in {eval_dst.relative_to(target)}")
        else:
            print(f"  kept existing {eval_dst.relative_to(target)}")

    install_memory_files(target, tool, dry_run)

    print_step("Agents, skills and commands")
    default_model = plan.get("model")
    failures = []
    for kind, item in components(plan):
        name = str(item["name"])
        agent_model = item.get("model") if kind == "agent" else None
        prompt, rel_path = build_prompt(kind, item, generator, agent_model)
        component_path = target / rel_path
        if component_path.exists():
            action = "would keep" if dry_run else "kept"
            print(f"  [{kind}] {name} -> {rel_path} ({action} existing file)")
            continue
        if dry_run:
            print(f"  [{kind}] {name} -> {rel_path}")
            print("  ---- prompt ----")
            print("\n".join(f"  {line}" for line in prompt.splitlines()))
            print("  ----------------")
            continue

        print(f"  [{kind}] {name} -> {rel_path} ...", flush=True)
        code, stdout, stderr = run_agent(
            generator, prompt, target, write=True, timeout=AGENT_TIMEOUT, model=default_model
        )
        if code == 0 and (target / rel_path).is_file():
            print("    ok")
        else:
            output = "\n".join(part for part in (stderr.strip(), stdout.strip()) if part)
            reason = output[-300:] or f"exit code {code}, file not written"
            print(f"    FAILED: {reason}")
            failures.append(f"{kind}/{name}")

    if failures:
        raise WorkflowError(f"these components failed: {', '.join(failures)}")
    if dry_run:
        print(f"\n== Sync targets: {', '.join(harnesses)}")
        print("  would sync canonical files from .awd-builder/canonical to each harness")
    else:
        print_step("Sync harnesses")
        exclusions = workflow_sync_exclusions(plan)
        sync_kwargs = {"active_agents_harness": resolve_active_agents_harness(target, harnesses, plan)}
        if exclusions:
            sync_kwargs["exclusions"] = exclusions
        sync_workflow(target, harnesses, **sync_kwargs)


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
    init.add_argument("path", nargs="?", default=".", help='project folder (default: current folder)')
    init.add_argument("--force", action="store_true", help="overwrite an existing plan")
    init.set_defaults(func=run_init)

    run_parser = actions.add_parser("run", help="scaffold the workflow described in the plan")
    run_parser.add_argument("path", nargs="?", default=".", help='project folder (default: current folder)')
    run_parser.add_argument("--plan", default=PLAN_FILE, help=f"plan file, relative to the project folder (default: {PLAN_FILE})")
    run_parser.add_argument("--dry-run", action="store_true", help="print what would happen, including prompts, and change nothing")
    run_parser.set_defaults(func=run)
