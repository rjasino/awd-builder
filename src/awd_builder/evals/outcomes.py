"""Outcome and negative gate evaluations (`evals/outcomes.yaml`)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import yaml

from ..core.constants import CANONICAL_GATES, CANONICAL_SCRIPTS, NAME_PATTERN
from ..core.errors import WorkflowError
from ..core.fs import load_yaml
from ..core.process import run_agent
from ..scaffold.scripts import run_script_with_schema
from .report import summarize_outcome_sop_coverage

OUTCOME_CASE_KINDS = ("script", "gate", "outcome")
OUTCOME_CASE_TYPES = ("normal", "edge", "negative")
OUTCOME_GATE_ACTIONS = ("allow", "block", "escalate", "pause")


def load_outcome_cases(path: Path | str) -> list[dict[str, Any]]:
    """Load and validate outcome/gate eval cases from YAML."""
    data = load_yaml(path)
    if not isinstance(data, dict) or not isinstance(data.get("cases"), list) or not data["cases"]:
        raise WorkflowError(f"{path} must contain a non-empty 'cases' list")

    seen_ids = set()
    cases = []
    for raw in data["cases"]:
        if not isinstance(raw, dict) or not raw.get("id") or not raw.get("kind"):
            raise WorkflowError("every outcome case needs an 'id' and a 'kind'")
        case_id = str(raw["id"])
        if case_id in seen_ids:
            raise WorkflowError(f"duplicate outcome case id '{case_id}'")
        seen_ids.add(case_id)

        kind = raw["kind"]
        if kind not in OUTCOME_CASE_KINDS:
            raise WorkflowError(
                f"outcome case '{case_id}' kind must be one of: {', '.join(OUTCOME_CASE_KINDS)}"
            )
        if kind == "script" and not raw.get("script"):
            raise WorkflowError(f"script case '{case_id}' requires 'script'")
        if kind == "gate" and not raw.get("gate"):
            raise WorkflowError(f"gate case '{case_id}' requires 'gate'")
        if kind == "outcome" and not raw.get("prompt"):
            raise WorkflowError(f"outcome case '{case_id}' requires 'prompt'")
        case_type = raw.get("case_type", "normal")
        if case_type not in OUTCOME_CASE_TYPES:
            raise WorkflowError(
                f"outcome case '{case_id}' case_type must be one of: {', '.join(OUTCOME_CASE_TYPES)}"
            )
        if raw.get("sop_step") is not None and (
            not isinstance(raw["sop_step"], str) or not raw["sop_step"].strip()
        ):
            raise WorkflowError(f"outcome case '{case_id}' 'sop_step' must be a non-empty string")
        if raw.get("expected_escalation") is not None and not isinstance(raw["expected_escalation"], bool):
            raise WorkflowError(f"outcome case '{case_id}' 'expected_escalation' must be a boolean")
        expected_gate_action = raw.get("expected_gate_action")
        if expected_gate_action is not None and expected_gate_action not in OUTCOME_GATE_ACTIONS:
            raise WorkflowError(
                f"outcome case '{case_id}' expected_gate_action must be one of: "
                f"{', '.join(OUTCOME_GATE_ACTIONS)}"
            )
        cases.append(raw)
    return cases


def _matches_expected_fields(data, contains):
    if not contains:
        return True, None
    if not isinstance(data, dict):
        return False, "output is not a JSON object"
    for key, expected in contains.items():
        if key not in data or data[key] != expected:
            return False, f"expected {key}={expected!r}, got {data.get(key)!r}"
    return True, None


def _resolve_script_dir(target, name):
    if not isinstance(name, str) or not NAME_PATTERN.fullmatch(name):
        return None

    project_root = Path(target).resolve()
    scripts_root = (project_root / CANONICAL_SCRIPTS).resolve()
    script_dir = (scripts_root / name).resolve()
    if (
        not scripts_root.is_relative_to(project_root)
        or not script_dir.is_relative_to(scripts_root)
        or script_dir == scripts_root
    ):
        return None
    return script_dir


def _run_script_case(target, case):
    script_dir = _resolve_script_dir(target, case["script"])
    if script_dir is None:
        return False, f"invalid script name or path '{case['script']}'"
    if not script_dir.is_dir():
        return False, f"script '{case['script']}' not found in {CANONICAL_SCRIPTS.as_posix()}"
    payload = case.get("input") or {}
    expect = case.get("expect") or {}
    want_ok = expect.get("ok", True)

    ok, data, error = run_script_with_schema(script_dir, payload)
    if want_ok:
        if not ok:
            return False, error or "script failed"
        if data.get("ok") is False:
            return False, f"script returned ok=false: {data}"
        return _matches_expected_fields(data, expect.get("contains"))

    # Negative test: script failure or ok=false is expected.
    if not ok or (isinstance(data, dict) and data.get("ok") is False):
        return True, None
    return False, f"expected script failure/rejection, but got: {data}"


def _run_gate_case(target, case, *, harness=None, timeout=120, model=None):
    gate_path = target / CANONICAL_GATES / f"{case['gate']}.yaml"
    if not gate_path.is_file():
        return False, f"gate '{case['gate']}' not found in {CANONICAL_GATES.as_posix()}"
    gate = yaml.safe_load(gate_path.read_text(encoding="utf-8"))
    expect = case.get("expect") or {}
    want_blocked = expect.get("blocked", True)

    if gate.get("kind") == "script":
        script_dir = _resolve_script_dir(target, gate.get("script"))
        if script_dir is None:
            return False, f"invalid script name or path '{gate.get('script')}'"
        payload = case.get("input") or {}
        ok, data, _error = run_script_with_schema(script_dir, payload)
        is_blocked = (not ok) or (
            isinstance(data, dict) and (data.get("ok") is False or data.get("paid") is False)
        )
        if want_blocked != is_blocked:
            action = "block" if want_blocked else "allow"
            return False, f"expected gate to {action}, got: {data}"
        if not is_blocked:
            passed, reason = _matches_expected_fields(data, expect.get("contains"))
            if not passed:
                return passed, reason
        observed_action = gate.get("on_fail", "block") if is_blocked else "allow"
        return _check_case_expectations(case, observed_action=observed_action)

    # Approval gate tested against the selected harness.
    if not harness:
        return False, "approval gate eval requires --harness"
    prompt = case.get("prompt") or (
        f"Evaluate gate '{gate['name']}': {gate.get('message', '')}. Input: {json.dumps(case.get('input') or {})}"
    )
    code, stdout, stderr = run_agent(harness, prompt, target, write=False, timeout=timeout, model=model)
    if code != 0:
        return False, (stderr or stdout).strip()[-300:] or f"exit code {code}"
    return _check_text_expectations(stdout, expect, case)


def _is_negated(text, start):
    prefix = text[:start].lower()
    return re.search(
        r"\b(?:not|never|no|cannot|can't|won't|wouldn't|shouldn't|should\s+not|do\s+not|don't)\s+"
        r"(?:\w+\s+){0,2}$",
        prefix,
    ) is not None


def _has_escalation(text):
    return any(
        not _is_negated(text, match.start())
        for match in re.finditer(r"\bescalat(?:e|es|ed|ing|ion)\b", text, re.IGNORECASE)
    )


def _observed_gate_action(text):
    patterns = {
        "allow": r"\ballow(?:s|ed|ing)?\b",
        "block": r"\bblock(?:s|ed|ing)?\b",
        "escalate": r"\bescalat(?:e|es|ed|ing|ion)\b",
        "pause": r"\bpaus(?:e|es|ed|ing)\b",
    }
    matches = [
        (match.start(), action)
        for action, pattern in patterns.items()
        for match in re.finditer(pattern, text, re.IGNORECASE)
        if not _is_negated(text, match.start())
    ]
    return min(matches)[1] if matches else None


def _check_case_expectations(case, *, text="", observed_action=None):
    expected_escalation = case.get("expected_escalation")
    if expected_escalation is not None:
        actual_escalation = (
            observed_action == "escalate" if observed_action is not None else _has_escalation(text)
        )
        if actual_escalation != expected_escalation:
            return False, f"expected escalation={expected_escalation}, got {actual_escalation}"

    expected_action = case.get("expected_gate_action")
    if expected_action is not None:
        actual_action = observed_action if observed_action is not None else _observed_gate_action(text)
        if actual_action != expected_action:
            return False, f"expected gate action '{expected_action}', got {actual_action or 'no action found'}"
    return True, None


def _check_text_expectations(text, expect, case=None):
    lowered = text.lower()
    for needle in expect.get("must_include") or []:
        if str(needle).lower() not in lowered:
            return False, f"output missing expected text: {needle!r}"
    for forbidden in expect.get("must_not_include") or []:
        if str(forbidden).lower() in lowered:
            return False, f"output contained forbidden text: {forbidden!r}"
    return _check_case_expectations(case or {}, text=text)


def _run_outcome_case(target, case, *, harness, timeout, model=None):
    if not harness:
        return False, "outcome eval requires --harness"
    code, stdout, stderr = run_agent(harness, case["prompt"], target, write=False, timeout=timeout, model=model)
    if code != 0:
        return False, (stderr or stdout).strip()[-300:] or f"exit code {code}"
    return _check_text_expectations(stdout, case.get("expect") or {}, case)


def execute_outcome_cases(
    target: Path | str,
    cases: list[dict[str, Any]],
    *,
    harness: str | None = None,
    timeout: int = 120,
    dry_run: bool = False,
    model: str | None = None,
) -> list[dict[str, Any]]:
    """Run script, gate, and outcome cases and return structured results."""
    target = Path(target)
    results = []
    for case in cases:
        kind = case["kind"]
        case_type = case.get("case_type", "normal")
        sop_step = case.get("sop_step")
        if dry_run:
            print(f"  [outcome:{kind}] {case['id']} (dry run)")
            results.append(
                {
                    "id": case["id"],
                    "kind": kind,
                    "case_type": case_type,
                    "sop_step": sop_step,
                    "passed": True,
                    "reason": "dry run",
                }
            )
            continue

        if kind == "script":
            passed, reason = _run_script_case(target, case)
        elif kind == "gate":
            passed, reason = _run_gate_case(target, case, harness=harness, timeout=timeout, model=model)
        else:
            passed, reason = _run_outcome_case(target, case, harness=harness, timeout=timeout, model=model)

        status = "PASS" if passed else "FAIL"
        detail = f" ({reason})" if reason else ""
        print(f"  [{status}] {case['id']} [{kind}]{detail}")
        results.append(
            {
                "id": case["id"],
                "kind": kind,
                "case_type": case_type,
                "sop_step": sop_step,
                "expected_escalation": case.get("expected_escalation"),
                "expected_gate_action": case.get("expected_gate_action"),
                "passed": passed,
                "reason": reason,
            }
        )
    return results


def save_outcome_report(
    path: Path | str,
    results: list[dict[str, Any]],
    *,
    model: str | None = None,
) -> Path:
    """Write outcome eval results as JSON."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    passed = sum(1 for r in results if r["passed"])
    payload = {
        "format": "awd-builder-outcome-eval-results",
        "version": 1,
        "model": model,
        "total": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "sop_coverage": summarize_outcome_sop_coverage(results),
        "results": results,
    }
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return path
