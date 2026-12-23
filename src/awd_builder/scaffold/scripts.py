"""Scaffold and execute deterministic canonical scripts and gates."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import yaml

from ..core.constants import (
    CANONICAL_AGENTS,
    CANONICAL_COMMANDS,
    CANONICAL_GATES,
    CANONICAL_MANIFEST,
    CANONICAL_SCRIPTS,
    CANONICAL_SKILLS,
    DEFAULT_SCRIPT_RUNTIME,
    SCRIPT_RUNTIMES,
    resolve_script_runtime,
    resolved_scripts,
)
from ..core.errors import WorkflowError
from ..plan.exclusions import component_sop_steps, components
from ..plan.validation import validate_plan
from .manifest import load_canonical_manifest, record_canonical_file, save_canonical_manifest
from .prompts import print_step

ENTRYPOINTS = {
    "python": "run.py",
    "shell": "run.sh",
    "node": "run.js",
}


def script_entrypoint(runtime: str) -> str:
    """Return the default entrypoint filename for a script runtime."""
    return ENTRYPOINTS.get(runtime, ENTRYPOINTS[DEFAULT_SCRIPT_RUNTIME])


def _python_starter(script):
    """Render a deterministic Python starter script with input-schema checks."""
    name = script["name"]
    desc = script["description"]
    required_in = (script.get("input_schema") or {}).get("required") or []
    required_out = (script.get("output_schema") or {}).get("required") or []
    out_fields = {key: True if key in ("ok", "paid", "passed", "valid") else "" for key in required_out}
    if "ok" not in out_fields:
        out_fields["ok"] = True
    return (
        f'"""Deterministic script: {name} - {desc}"""\n\n'
        "import json\n"
        "import sys\n\n"
        f"REQUIRED_INPUTS = {required_in!r}\n"
        f"DEFAULT_OUTPUT = {out_fields!r}\n\n\n"
        "def main():\n"
        '    raw = sys.stdin.read().strip() or "{}"\n'
        "    payload = json.loads(raw)\n"
        "    missing = [key for key in REQUIRED_INPUTS if key not in payload]\n"
        "    if missing:\n"
        '        print(json.dumps({"ok": False, "error": f"missing required inputs: {missing}"}))\n'
        "        return 1\n"
        "    result = dict(DEFAULT_OUTPUT)\n"
        "    print(json.dumps(result))\n"
        "    return 0\n\n\n"
        'if __name__ == "__main__":\n'
        "    raise SystemExit(main())\n"
    )


def _shell_starter(script):
    """Render a starter shell script."""
    return (
        "#!/usr/bin/env sh\n"
        f"# Deterministic script: {script['name']} - {script['description']}\n"
        "set -eu\n"
        'printf \'{"ok": true}\\n\'\n'
    )


def _node_starter(script):
    """Render a starter Node.js script."""
    return (
        f"// Deterministic script: {script['name']} - {script['description']}\n"
        'const fs = require("fs");\n'
        'const raw = fs.readFileSync(0, "utf8").trim() || "{}";\n'
        "JSON.parse(raw);\n"
        'console.log(JSON.stringify({ ok: true }));\n'
    )


def _starter_content(script, runtime):
    if runtime == "python":
        return _python_starter(script)
    if runtime == "node":
        return _node_starter(script)
    return _shell_starter(script)


def script_spec_data(script):
    """Build the canonical spec.yaml contents for a script definition."""
    runtime = resolve_script_runtime(script)
    entry_name = script_entrypoint(runtime)
    return {
        "name": str(script["name"]),
        "description": script["description"],
        "runtime": runtime,
        "entrypoint": entry_name,
        "input_schema": script.get("input_schema") or {"type": "object"},
        "output_schema": script.get("output_schema") or {"type": "object"},
    }


def scaffold_scripts_and_gates(
    plan: dict[str, Any],
    target: Path,
    dry_run: bool,
    canonical_manifest: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Create canonical script and gate files defined in the plan (keeping existing files).

    Returns the list of script definitions whose entrypoint file was newly created
    (or would be created during dry_run).
    """
    scripts = resolved_scripts(plan)
    gates = plan.get("gates") or []
    if not scripts and not gates:
        return []

    owns_manifest = canonical_manifest is None
    if owns_manifest and not dry_run:
        canonical_manifest = load_canonical_manifest(target)
    print_step("Scripts and gates")
    if not dry_run:
        (target / CANONICAL_SCRIPTS).mkdir(parents=True, exist_ok=True)
        (target / CANONICAL_GATES).mkdir(parents=True, exist_ok=True)

    created_scripts: list[dict[str, Any]] = []
    for script in scripts:
        name = str(script["name"])
        runtime = script["runtime"]
        entry_name = script_entrypoint(runtime)
        script_dir = target / CANONICAL_SCRIPTS / name
        spec_path = script_dir / "spec.yaml"
        entry_path = script_dir / entry_name
        spec_data = script_spec_data(script)
        if dry_run:
            print(f"  [script] {name} -> {(CANONICAL_SCRIPTS / name).as_posix()}/")
            if not entry_path.exists():
                created_scripts.append(script)
            continue
        script_dir.mkdir(parents=True, exist_ok=True)
        if not spec_path.exists():
            spec_path.write_text(yaml.safe_dump(spec_data, sort_keys=False), encoding="utf-8")
            record_canonical_file(
                canonical_manifest,
                spec_path.relative_to(target).as_posix(),
                spec_path.read_bytes(),
                sop_steps=component_sop_steps(script),
            )
        if not entry_path.exists():
            entry_path.write_text(_starter_content(script, runtime), encoding="utf-8")
            record_canonical_file(
                canonical_manifest,
                entry_path.relative_to(target).as_posix(),
                entry_path.read_bytes(),
                sop_steps=component_sop_steps(script),
            )
            created_scripts.append(script)
            print(f"  [script] ok {(CANONICAL_SCRIPTS / name / entry_name).as_posix()}")
        else:
            print(f"  [script] kept existing {(CANONICAL_SCRIPTS / name / entry_name).as_posix()}")

    for gate in gates:
        name = str(gate["name"])
        gate_path = target / CANONICAL_GATES / f"{name}.yaml"
        gate_data = {
            "name": name,
            "kind": gate["kind"],
            "applies_to": list(gate["applies_to"]),
            "when": gate.get("when", "before"),
            "on_fail": gate.get("on_fail", "block"),
        }
        if gate.get("script"):
            gate_data["script"] = gate["script"]
        if gate.get("message"):
            gate_data["message"] = gate["message"]
        if gate.get("description"):
            gate_data["description"] = gate["description"]
        if dry_run:
            print(f"  [gate] {name} -> {(CANONICAL_GATES / f'{name}.yaml').as_posix()}")
            continue
        if not gate_path.exists():
            gate_path.write_text(yaml.safe_dump(gate_data, sort_keys=False), encoding="utf-8")
            record_canonical_file(
                canonical_manifest,
                gate_path.relative_to(target).as_posix(),
                gate_path.read_bytes(),
                sop_steps=component_sop_steps(gate),
            )
            print(f"  [gate] ok {(CANONICAL_GATES / f'{name}.yaml').as_posix()}")
        else:
            print(f"  [gate] kept existing {(CANONICAL_GATES / f'{name}.yaml').as_posix()}")

    if owns_manifest and canonical_manifest and canonical_manifest.get("files"):
        save_canonical_manifest(target, canonical_manifest)
    return created_scripts


def unreferenced_script_warnings(plan: dict[str, Any]) -> list[str]:
    """Return non-fatal warnings for scripts not referenced by any gate or component instructions."""
    scripts = plan.get("scripts") or []
    if not scripts:
        return []
    gated_scripts = {
        str(gate["script"])
        for gate in (plan.get("gates") or [])
        if gate.get("kind") == "script" and gate.get("script")
    }
    instruction_blobs = [
        str(item.get("instructions") or "")
        for _kind, item in components(plan)
    ]
    warnings = []
    for script in scripts:
        name = str(script["name"])
        if name in gated_scripts:
            continue
        if any(name in text for text in instruction_blobs):
            continue
        warnings.append(
            f"script '{name}' is not referenced by any gate or component instructions"
        )
    return warnings


def run_script_with_schema(
    script_dir: Path | str,
    payload: dict[str, Any],
    *,
    timeout: int = 30,
) -> tuple[bool, dict[str, Any] | None, str | None]:
    """Execute a canonical script with JSON stdin and validate required input/output keys."""
    script_dir = Path(script_dir)
    spec = yaml.safe_load((script_dir / "spec.yaml").read_text(encoding="utf-8"))
    runtime = resolve_script_runtime(spec)
    entry = script_dir / spec.get("entrypoint", script_entrypoint(runtime))
    resolved_script_dir = script_dir.resolve()
    resolved_entry = entry.resolve()
    if resolved_entry == resolved_script_dir or not resolved_entry.is_relative_to(resolved_script_dir):
        return False, None, "script entrypoint must remain inside its script directory"

    required_in = (spec.get("input_schema") or {}).get("required") or []
    missing_in = [key for key in required_in if key not in payload]
    if missing_in:
        return False, None, f"input schema missing required field(s): {', '.join(missing_in)}"

    if runtime == "python":
        cmd = [sys.executable, str(entry)]
    elif runtime == "node":
        cmd = ["node", str(entry)]
    else:
        cmd = ["sh", str(entry)]

    try:
        proc = subprocess.run(
            cmd,
            check=False,
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return False, None, f"script timed out after {timeout} seconds"
    if proc.returncode != 0:
        return False, None, (proc.stderr or proc.stdout).strip() or f"exit code {proc.returncode}"

    try:
        output = json.loads(proc.stdout.strip() or "{}")
    except json.JSONDecodeError as error:
        return False, None, f"script output is not valid JSON: {error}"

    if not isinstance(output, dict):
        return False, None, "script output must be a JSON object"

    required_out = (spec.get("output_schema") or {}).get("required") or []
    missing_out = [key for key in required_out if key not in output]
    if missing_out:
        return False, output, f"output schema missing required field(s): {', '.join(missing_out)}"

    return True, output, None


def _is_starter_stub(entry_path: Path, script: dict[str, Any], runtime: str) -> bool:
    """Return True when entry_path matches the generated starter stub for runtime."""
    try:
        current = entry_path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return False
    return current == _starter_content(script, runtime)


def _warn_stale_component_refs(target: Path, old_entry: str, output_fn) -> None:
    """Warn if existing canonical agents/skills/commands still mention old_entry."""
    for folder in (CANONICAL_AGENTS, CANONICAL_SKILLS, CANONICAL_COMMANDS):
        root = target / folder
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*.md")):
            try:
                text = path.read_text(encoding="utf-8")
            except OSError:
                continue
            if old_entry in text:
                rel = path.relative_to(target).as_posix()
                output_fn(f"  [warning] {rel} still mentions '{old_entry}' in prose")


def retrofit_script_runtime(
    plan: dict[str, Any],
    target: Path,
    runtime: str | None = None,
    *,
    script_name: str | None = None,
    dry_run: bool = False,
    plan_path: Path | None = None,
    output_fn=print,
) -> dict[str, Any]:
    """Retrofit script runtimes on an already-scaffolded workflow without modifying agents, skills, or commands.

    Returns a summary dict with keys: ``migrated``, ``kept_custom``, ``unchanged``.
    """
    target = Path(target)
    if runtime is not None and runtime not in SCRIPT_RUNTIMES:
        raise WorkflowError(f"runtime must be one of: {', '.join(SCRIPT_RUNTIMES)}")

    if runtime is not None:
        if script_name:
            matched = [s for s in (plan.get("scripts") or []) if str(s.get("name")) == script_name]
            if not matched:
                raise WorkflowError(f"script '{script_name}' not found in workflow plan")
            matched[0]["runtime"] = runtime
        else:
            plan["script_runtime"] = runtime
        validate_plan(plan)
        if plan_path is not None and not dry_run:
            plan_path.write_text(yaml.safe_dump(plan, sort_keys=False, allow_unicode=True), encoding="utf-8")

    scripts = resolved_scripts(plan)
    if script_name:
        target_scripts = [s for s in scripts if str(s["name"]) == script_name]
        if not target_scripts:
            raise WorkflowError(f"script '{script_name}' not found in workflow plan")
    else:
        target_scripts = scripts

    manifest = load_canonical_manifest(target) if not dry_run else None
    summary: dict[str, list[str]] = {"migrated": [], "kept_custom": [], "unchanged": []}
    stale_entries: set[str] = set()

    for script in target_scripts:
        name = str(script["name"])
        new_runtime = script["runtime"]
        new_entry = script_entrypoint(new_runtime)
        script_dir = target / CANONICAL_SCRIPTS / name
        spec_path = script_dir / "spec.yaml"

        old_spec = yaml.safe_load(spec_path.read_text(encoding="utf-8")) if spec_path.is_file() else {}
        if not isinstance(old_spec, dict):
            old_spec = {}
        old_runtime = resolve_script_runtime(old_spec) if old_spec else new_runtime
        old_entry = str(old_spec.get("entrypoint") or script_entrypoint(old_runtime))
        old_entry_path = script_dir / old_entry
        try:
            if Path(old_entry).is_absolute() or ".." in Path(old_entry).parts:
                raise ValueError
            old_entry_path.resolve().relative_to(script_dir.resolve())
        except (OSError, RuntimeError, ValueError):
            raise WorkflowError(f"unsafe entrypoint for script '{name}': {old_entry}") from None

        if old_runtime == new_runtime and (script_dir / new_entry).is_file():
            summary["unchanged"].append(name)
            continue

        new_entry_path = script_dir / new_entry
        if old_entry_path.is_file() and not _is_starter_stub(old_entry_path, script, old_runtime):
            output_fn(
                f"  [warning] script '{name}' has custom implementation in "
                f"{(CANONICAL_SCRIPTS / name / old_entry).as_posix()}; keeping custom script as is"
            )
            summary["kept_custom"].append(name)
            continue

        if new_entry_path.is_symlink() or (
            new_entry_path != old_entry_path
            and new_entry_path.exists()
            and not _is_starter_stub(new_entry_path, script, new_runtime)
        ):
            output_fn(
                f"  [warning] script '{name}' has an existing destination entrypoint in "
                f"{(CANONICAL_SCRIPTS / name / new_entry).as_posix()}; keeping custom script as is"
            )
            summary["kept_custom"].append(name)
            continue

        if dry_run:
            output_fn(
                f"  [would migrate] {name}: {old_runtime} ({old_entry}) -> {new_runtime} ({new_entry})"
            )
            summary["migrated"].append(name)
            if old_entry != new_entry:
                stale_entries.add(old_entry)
            continue

        script_dir.mkdir(parents=True, exist_ok=True)
        new_entry_path.write_text(_starter_content(script, new_runtime), encoding="utf-8")
        new_entry_rel = new_entry_path.relative_to(target).as_posix()
        record_canonical_file(
            manifest, new_entry_rel, new_entry_path.read_bytes(), sop_steps=component_sop_steps(script)
        )
        if old_entry != new_entry and old_entry_path.is_file():
            old_entry_rel = old_entry_path.relative_to(target).as_posix()
            old_entry_path.unlink()
            (manifest.get("files") or {}).pop(old_entry_rel, None)
            stale_entries.add(old_entry)

        spec_path.write_text(yaml.safe_dump(script_spec_data(script), sort_keys=False), encoding="utf-8")
        record_canonical_file(
            manifest,
            spec_path.relative_to(target).as_posix(),
            spec_path.read_bytes(),
            sop_steps=component_sop_steps(script),
        )
        output_fn(f"  [script] migrated {name}: {old_runtime} ({old_entry}) -> {new_runtime} ({new_entry})")
        summary["migrated"].append(name)

    if not dry_run and manifest is not None and (manifest.get("files") or (target / CANONICAL_MANIFEST).exists()):
        save_canonical_manifest(target, manifest)

    for old_entry in sorted(stale_entries):
        _warn_stale_component_refs(target, old_entry, output_fn)

    return summary
