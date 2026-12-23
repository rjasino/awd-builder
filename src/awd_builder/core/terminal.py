"""Lightweight, zero-dependency ANSI terminal styling helpers."""

from __future__ import annotations

import os
import sys
from collections.abc import Callable
from typing import TextIO

RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
CYAN = "\033[36m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
MAGENTA = "\033[35m"

_WINDOWS_VT_INITIALIZED = False


def _enable_windows_vt() -> None:
    """Enable ANSI escape sequence processing on Windows consoles when available."""
    global _WINDOWS_VT_INITIALIZED
    if _WINDOWS_VT_INITIALIZED or os.name != "nt":
        return
    _WINDOWS_VT_INITIALIZED = True
    try:
        os.system("")
    except OSError:
        pass


def supports_color(stream: TextIO | None = None) -> bool:
    """Return True when the target stream is an interactive TTY that accepts ANSI colors."""
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("TERM", "").lower() == "dumb":
        return False
    target = stream if stream is not None else sys.stdout
    try:
        is_tty = bool(target.isatty())
    except AttributeError:
        return False
    if is_tty:
        _enable_windows_vt()
    return is_tty


def style(text: str, *codes: str, enabled: bool = True) -> str:
    """Wrap text with ANSI SGR codes when styling is enabled."""
    if not enabled or not codes:
        return text
    return f"{''.join(codes)}{text}{RESET}"


def section_header(text: str, *, enabled: bool = True) -> str:
    """Style a primary section header."""
    return style(text, BOLD, CYAN, enabled=enabled)


def warning_header(text: str, *, enabled: bool = True) -> str:
    """Style a clarification or warning header."""
    return style(text, BOLD, YELLOW, enabled=enabled)


def question_label(text: str, *, enabled: bool = True) -> str:
    """Style a question progress/topic label such as '[1/7] Workflow Goal'."""
    return style(text, BOLD, CYAN, enabled=enabled)


def question_text(text: str, *, enabled: bool = True) -> str:
    """Style the main question prompt text."""
    return style(text, BOLD, enabled=enabled)


def hint_text(text: str, *, enabled: bool = True) -> str:
    """Style secondary guidance, examples, or option lists."""
    return style(text, DIM, enabled=enabled)


def answer_prompt(default: str = "", *, required: bool = False, enabled: bool = True) -> str:
    """Build an inline Answer prompt with distinct coloration and trailing reset."""
    prefix = style("Answer", BOLD, GREEN, enabled=enabled)
    if default:
        meta = style(f" [default: {default}]", DIM, enabled=enabled)
    elif required:
        meta = style(" (required)", YELLOW, enabled=enabled)
    else:
        meta = ""
    colon = style(": ", BOLD, GREEN, enabled=enabled)
    return f"{prefix}{meta}{colon}"


def resolve_color(output_fn: Callable[[str], None], use_color: bool | None) -> bool:
    """Enable ANSI color only when requested or printing to an interactive TTY."""
    if use_color is not None:
        return use_color
    return output_fn is print and supports_color()


def ask(
    prompt_text: str,
    default: str = "",
    *,
    label: str = "",
    hint: str = "",
    required: bool = False,
    input_fn: Callable[[str], str] = input,
    output_fn: Callable[[str], None] = print,
    use_color: bool | None = None,
) -> str:
    """Prompt the user for a single line of input with structured labeling and optional styling."""
    colored = resolve_color(output_fn, use_color)
    lines = [""]
    if label:
        lines.append(question_label(label, enabled=colored))
    lines.append(question_text(prompt_text, enabled=colored))
    if hint:
        lines.append(f"  {hint_text(hint, enabled=colored)}")
    output_fn("\n".join(lines))
    prompt = answer_prompt(default, required=required, enabled=colored)
    answer = input_fn(prompt).strip()
    return answer if answer else default
