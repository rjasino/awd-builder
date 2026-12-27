"""Workflow memory installation and .gitignore helpers."""

import shutil

from ..core.constants import (
    CANONICAL_COMMANDS,
    CANONICAL_SKILLS,
    EXTERNAL_SKILLS_MANIFEST_GITIGNORE,
    HARNESS_OUTPUT_GITIGNORE_RULES,
    MEMORY_COMMAND_FILE,
    MEMORY_FILE,
    MEMORY_GITIGNORE,
    MEMORY_SKILL_DIR,
    MEMORY_SKILL_NAME,
    RUNS_GITIGNORE,
    STATE_GITIGNORE,
    SYNC_MANIFEST_GITIGNORE,
)
from ..core.fs import ensure_gitignore_rules
from .prompts import print_step


def ensure_gitignore(target):
    """Ignore private memory, local state/manifests, and generated harness outputs."""
    return ensure_gitignore_rules(
        target,
        (
            ("# Private awd-builder workflow memory", MEMORY_GITIGNORE),
            ("# Local awd-builder active harness state", STATE_GITIGNORE),
            ("# Local awd-builder workflow run traces", RUNS_GITIGNORE),
            ("# Local awd-builder sync output manifest", SYNC_MANIFEST_GITIGNORE),
            ("# Local awd-builder external skills manifest", EXTERNAL_SKILLS_MANIFEST_GITIGNORE),
            *(("# Generated awd-builder harness output", rule) for rule in HARNESS_OUTPUT_GITIGNORE_RULES),
        ),
    )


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


def install_memory_files(target, tool, dry_run):
    """Install canonical workflow-memory skill, /memory command, and memory store."""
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
