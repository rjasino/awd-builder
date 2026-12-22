"""Subprocess execution and agentic CLI invocation helpers."""

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from .constants import TOOLS
from .errors import WorkflowError


def find_executable(name):
    """Return the path to an executable on PATH or raise WorkflowError."""
    path = shutil.which(name)
    if not path:
        raise WorkflowError(f"'{name}' was not found on PATH")
    return path


def validate_eval_harness_installed(harness):
    """Fail early when the selected eval runtime CLI is unavailable."""
    if harness == "codex":
        cli = "codex"
    elif harness in TOOLS:
        cli = TOOLS[harness]["cli"]
    else:
        raise WorkflowError(f"eval execution for '{harness}' is not supported")

    try:
        return find_executable(cli)
    except WorkflowError as error:
        raise WorkflowError(
            f"the {harness} eval harness requires the '{cli}' CLI installed and available on PATH"
        ) from error


def run_checked(args, cwd):
    """Run a subprocess and raise WorkflowError if it exits non-zero."""
    result = subprocess.run(
        args,
        cwd=cwd,
        check=False,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != 0:
        output = (result.stderr or result.stdout).strip()
        raise WorkflowError(
            f"command failed ({result.returncode}): {' '.join(args)}\n{output[-800:]}"
        )
    return result


def run_agent(tool_name, prompt, cwd, *, write, timeout, model=None, agent="build"):
    """Send one non-interactive prompt to the chosen agentic CLI.

    write=True lets the agent edit files. write=False runs in read-only mode.
    model=None uses the CLI's default model.
    Returns (returncode, stdout, stderr).
    """
    tool = TOOLS[tool_name]
    exe = find_executable(tool["cli"])
    model_args = ["--model", model] if model else []

    if tool_name == "claude-code":
        args = [
            exe,
            "-p",
            "--permission-mode",
            "acceptEdits" if write else "plan",
            *model_args,
        ]
        return run(args, cwd, {"input": prompt}, timeout)

    if tool_name == "codex":
        args = [
            exe,
            "exec",
            "--sandbox",
            "workspace-write" if write else "read-only",
            "--ephemeral",
            "--skip-git-repo-check",
            *model_args,
            "-",
        ]
        return run(args, cwd, {"input": prompt}, timeout)

    if tool_name == "antigravity":
        args = [
            exe,
            "-p",
            "",
            "--input-format",
            "stream-json",
            "--output-format",
            "stream-json",
            "--mode",
            "accept-edits" if write else "plan",
            *model_args,
        ]
        stream_input = (
            json.dumps({"event": "user", "message": {"content": prompt}}) + "\n"
        )
        code, stdout, stderr = run(args, cwd, {"input": stream_input}, timeout)
        if code != 0:
            return code, stdout, stderr
        payload = _extract_antigravity_result(stdout)
        if payload is None:
            return 1, "", stderr or "Antigravity returned invalid JSON output"
        if payload.get("status") != "SUCCESS":
            detail = (
                payload.get("error")
                or f"Antigravity finished with status {payload.get('status', 'unknown')}"
            )
            return 1, "", "\n".join(part for part in (stderr, str(detail)) if part)
        response = payload.get("response")
        if not isinstance(response, str):
            return 1, "", stderr or "Antigravity returned no response text"
        return code, response, stderr

    with tempfile.TemporaryDirectory() as temp_dir:
        prompt_file = Path(temp_dir) / "prompt.md"
        prompt_file.write_text(prompt, encoding="utf-8")
        args = [exe, "run"]
        if tool_name == "opencode" and agent:
            # Ignore a project's workflow default agent (for example, game-producer)
            # for awd-builder automation; use OpenCode's standard build agent.
            args += ["--agent", agent]
        if write:
            args.append("--auto")
        args += [
            *model_args,
            "--file",
            str(prompt_file),
            "Follow the attached instructions.",
        ]
        return run(args, cwd, {"stdin": subprocess.DEVNULL}, timeout)


def _extract_antigravity_result(stdout):
    """Extract the terminal result payload from Antigravity stream-json output."""
    if not isinstance(stdout, str) or not stdout.strip():
        return None
    result_payload = None
    for line in stdout.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        try:
            item = json.loads(stripped)
        except json.JSONDecodeError:
            continue
        if not isinstance(item, dict):
            continue
        if item.get("event") == "result" and isinstance(item.get("result"), dict):
            result_payload = item["result"]
    return result_payload


def run_codex_eval(prompt, cwd, *, timeout):
    """Run one routing case with Codex in a non-interactive read-only sandbox."""
    exe = find_executable("codex")
    args = [
        exe,
        "exec",
        "--sandbox",
        "read-only",
        "--ephemeral",
        "--skip-git-repo-check",
        "-",
    ]
    return run(args, cwd, {"input": prompt}, timeout)


def run(args, cwd, stdin_options, timeout):
    """Execute a subprocess with timeout handling, returning (code, stdout, stderr)."""
    try:
        result = subprocess.run(
            args,
            cwd=cwd,
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            **stdin_options,
        )
    except subprocess.TimeoutExpired as error:
        raise WorkflowError(f"agent timed out after {timeout}s") from error
    return result.returncode, result.stdout, result.stderr
