"""Onboarding skill, command, canonical schema, and profile initialization."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import yaml

from ..core.constants import (
    CANONICAL_COMMANDS,
    CANONICAL_SKILLS,
    ONBOARDING_COMMAND_FILE,
    ONBOARDING_SCHEMA_FILE,
    ONBOARDING_SKILL_DIR,
    ONBOARDING_SKILL_NAME,
    PROFILE_FILE,
)
from .memory import copy_missing_files
from .prompts import print_step


def build_onboarding_schema(sop: dict[str, Any]) -> dict[str, Any]:
    """Build canonical onboarding.yaml content from an SOP mapping."""
    raw = sop.get("onboarding")
    if isinstance(raw, dict):
        return {
            "required": bool(raw.get("required", True)),
            "schema_version": int(raw.get("schema_version", 1)),
            "audience": list(raw.get("audience") or []),
            "prerequisites": list(raw.get("prerequisites") or []),
            "checklist": list(raw.get("checklist") or []),
            "profile_fields": [dict(field) for field in (raw.get("profile_fields") or [])],
        }
    return {
        "required": True,
        "schema_version": 1,
        "audience": list(sop.get("actors") or []),
        "prerequisites": [],
        "checklist": [
            f"Review workflow scope: {sop.get('summary', '').strip()}".strip(),
            "Confirm you understand the workflow rules and required human approvals.",
        ],
        "profile_fields": [],
    }


def _should_write_schema(schema_path: Path, schema: dict[str, Any]) -> bool:
    if not schema_path.exists():
        return True
    try:
        existing = yaml.safe_load(schema_path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError):
        return False
    if not isinstance(existing, dict):
        return False
    existing_version = existing.get("schema_version", 1)
    new_version = schema.get("schema_version", 1)
    return (
        isinstance(existing_version, int)
        and not isinstance(existing_version, bool)
        and new_version > existing_version
    )


def install_onboarding_files(target: Path, sop: dict[str, Any] | None, dry_run: bool) -> None:
    """Install canonical onboarding skill, /onboard command, schema, and profile for SOP workflows."""
    if sop is None:
        return

    print_step("Workflow onboarding")
    schema = build_onboarding_schema(sop)
    schema_path = target / ONBOARDING_SCHEMA_FILE
    skill_dst = target / CANONICAL_SKILLS / ONBOARDING_SKILL_NAME
    command_dst = target / CANONICAL_COMMANDS / "onboard.md"
    profile_path = target / PROFILE_FILE

    if dry_run:
        print(f"  would install canonical onboarding schema -> {schema_path}")
        print(f"  would install canonical onboarding skill -> {skill_dst}")
        print(f"  would install canonical /onboard command -> {command_dst}")
        print(f"  would initialize {profile_path} if it does not exist")
        return

    if _should_write_schema(schema_path, schema):
        schema_path.parent.mkdir(parents=True, exist_ok=True)
        schema_path.write_text(yaml.safe_dump(schema, sort_keys=False, allow_unicode=True), encoding="utf-8")
        print(f"  wrote {schema_path.relative_to(target)} (schema_version={schema['schema_version']})")
    else:
        print(f"  kept existing {schema_path.relative_to(target)}")

    if copy_missing_files(ONBOARDING_SKILL_DIR, skill_dst):
        print(f"  installed canonical skill in {skill_dst.relative_to(target)}")
    else:
        print(f"  kept existing {skill_dst.relative_to(target)}")

    command_dst.parent.mkdir(parents=True, exist_ok=True)
    if not command_dst.exists():
        shutil.copyfile(ONBOARDING_COMMAND_FILE, command_dst)
        print(f"  installed {command_dst.relative_to(target)}")
    else:
        print(f"  kept existing {command_dst.relative_to(target)}")

    if not profile_path.exists():
        profile_path.parent.mkdir(parents=True, exist_ok=True)
        profile_payload = {
            "version": 1,
            "onboarding": {
                "required": schema["required"],
                "completed": False,
                "completed_at": None,
                "schema_version": 0,
            },
            "user": {
                "role": None,
                "preferences": {},
            },
            "context": {},
        }
        profile_path.write_text(json.dumps(profile_payload, indent=2) + "\n", encoding="utf-8")
        print(f"  initialized {PROFILE_FILE}")
    else:
        print(f"  kept existing {PROFILE_FILE}")
