"""Load canonical gates/scripts and project gate enforcement into synced outputs."""

from __future__ import annotations

from collections.abc import Iterable
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any

import yaml

from ..core.constants import (
    CANONICAL_GATES,
    CANONICAL_SCRIPTS,
    HARNESS_CAPABILITIES,
    ONBOARDING_SCHEMA_FILE,
    PROFILE_FILE,
    resolve_script_runtime,
)
from ..core.errors import WorkflowError

PROMPT_ONLY_GATE_HARNESSES = {"codex", "pi", "github-copilot", "cursor"}
ONBOARDING_EXEMPT_ROUTES = frozenset({"command/onboard", "command/memory"})
ONBOARDING_GATE_NAME = "require-onboarding"


def load_canonical_scripts(target: Path) -> dict[str, dict[str, Any]]:
    """Return {script_name: spec_dict} from .awd-builder/canonical/scripts/."""
    scripts_dir = target / CANONICAL_SCRIPTS
    if not scripts_dir.is_dir():
        return {}
    specs = {}
    for spec_file in sorted(scripts_dir.glob("*/spec.yaml")):
        data = yaml.safe_load(spec_file.read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("name"):
            specs[str(data["name"])] = data
    return specs


def load_canonical_gates(target: Path) -> list[dict[str, Any]]:
    """Return sorted gate dicts from .awd-builder/canonical/gates/."""
    gates_dir = target / CANONICAL_GATES
    if not gates_dir.is_dir():
        return []
    gates = []
    for gate_file in sorted(gates_dir.glob("*.yaml")):
        data = yaml.safe_load(gate_file.read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("name"):
            gates.append(data)
    return gates


def load_onboarding_gate(target: Path) -> dict[str, Any] | None:
    """Return a synthetic mandatory onboarding gate when onboarding.yaml requires it."""
    schema_path = target / ONBOARDING_SCHEMA_FILE
    if not schema_path.is_file():
        return None
    try:
        data = yaml.safe_load(schema_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, yaml.YAMLError) as error:
        raise WorkflowError(f"could not read onboarding schema {schema_path}: {error}") from error
    if not isinstance(data, dict):
        raise WorkflowError(f"onboarding schema {schema_path} must be a YAML mapping")
    required = data.get("required", True)
    if not isinstance(required, bool):
        raise WorkflowError(f"'required' in onboarding schema {schema_path} must be a boolean")
    if required is False:
        return None
    schema_version = data.get("schema_version", 1)
    if isinstance(schema_version, bool) or not isinstance(schema_version, int) or schema_version < 1:
        schema_version = 1
    return {
        "name": ONBOARDING_GATE_NAME,
        "kind": "onboarding",
        "when": "before",
        "on_fail": "block",
        "schema_version": schema_version,
        "applies_to": ["agent/*", "command/*"],
    }


def matching_gates(gates: Iterable[dict[str, Any]], route: str) -> list[dict[str, Any]]:
    """Return gates whose applies_to patterns match the canonical route."""
    matched = []
    for gate in gates:
        if gate.get("kind") == "onboarding" and route in ONBOARDING_EXEMPT_ROUTES:
            continue
        patterns = gate.get("applies_to") or []
        if any(fnmatchcase(route, pattern) for pattern in patterns):
            matched.append(gate)
    return matched


def _script_command(script_name, scripts):
    spec = scripts.get(script_name) or {}
    runtime = resolve_script_runtime(spec)
    entry = spec.get("entrypoint") or {"python": "run.py", "node": "run.js"}.get(runtime, "run.sh")
    rel = (CANONICAL_SCRIPTS / script_name / entry).as_posix()
    if runtime == "node":
        return f"node {rel}"
    if runtime == "python":
        return f"python {rel}"
    return f"sh {rel}"


def append_gate_instructions(
    body: str,
    gates: Iterable[dict[str, Any]],
    scripts: dict[str, dict[str, Any]],
) -> str:
    """Append a Mandatory Gates section to an agent, command, or skill body when gates match."""
    gates = list(gates)
    if not gates:
        return body
    gate_lines = []
    for gate in gates:
        when = gate.get("when", "before").upper()
        on_fail = gate.get("on_fail", "block").upper()
        name = gate["name"]
        if gate.get("kind") == "onboarding":
            schema_version = gate.get("schema_version", 1)
            detail = (
                f"Verify `{PROFILE_FILE}` exists with `\"version\": 1`, `\"onboarding.completed\": true`, "
                f"`\"onboarding.schema_version\": {schema_version}`, and all required fields from "
                f"`{ONBOARDING_SCHEMA_FILE.as_posix()}` populated. If missing or incomplete, STOP and direct "
                "the user to run `/onboard` (or `/onboard update` if only new fields are missing, or "
                "`/memory import <bundle>` to restore from another machine). On failure: BLOCK."
            )
        elif gate.get("kind") == "script":
            script_name = gate["script"]
            cmd = _script_command(script_name, scripts)
            detail = f"Run `{cmd}` with JSON input on stdin. On failure or false result: {on_fail}."
        else:
            msg = gate.get("message") or gate.get("description") or "Confirm with the user before proceeding."
            detail = f"Require explicit human approval: {msg} (on decline: {on_fail})."
        gate_lines.append(f"- **{name}** ({when}): {detail}")

    lines = body.splitlines()
    heading_index = next(
        (index for index, line in enumerate(lines) if line.strip() == "## Mandatory Gates"),
        None,
    )
    if heading_index is None:
        return body.rstrip() + "\n\n## Mandatory Gates\n\n" + "\n".join(gate_lines) + "\n"

    section_end = next(
        (
            index
            for index in range(heading_index + 1, len(lines))
            if lines[index].lstrip().startswith("## ") and not lines[index].lstrip().startswith("### ")
        ),
        len(lines),
    )
    existing_lines = {
        line.strip()
        for line in lines[heading_index + 1 : section_end]
        if line.strip().startswith("- ")
    }
    missing_lines = []
    for gate_line in gate_lines:
        if gate_line not in existing_lines:
            missing_lines.append(gate_line)
            existing_lines.add(gate_line)
    if not missing_lines:
        return body

    insertion = section_end
    if insertion > heading_index + 1 and lines[insertion - 1].strip():
        missing_lines.insert(0, "")
    if insertion < len(lines) and lines[insertion].strip():
        missing_lines.append("")
    lines[insertion:insertion] = missing_lines
    return "\n".join(lines).rstrip() + "\n"


def gate_enforcement_warnings(
    harness: str,
    route: str,
    gates: Iterable[dict[str, Any]],
) -> list[str]:
    """Return warnings when a gate relies on prompt-level enforcement on a harness."""
    if not gates:
        return []
    kind = route.split("/", 1)[0]
    profile = HARNESS_CAPABILITIES.get(harness, {})
    warnings = []
    for gate in gates:
        if gate.get("kind") == "onboarding":
            continue
        cap_key = "script_gates" if gate.get("kind") == "script" else "approval_gates"
        level = profile.get(cap_key, "unsupported")
        if level == "instruction" or (level == "partial" and kind == "command"):
            warnings.append(
                f"{harness}: gate '{gate['name']}' on {route} relies on prompt-level enforcement"
            )
        elif level == "unsupported":
            warnings.append(
                f"{harness}: gate '{gate['name']}' on {route} is unsupported"
            )
    return warnings
