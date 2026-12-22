"""Assert CLI help output matches baseline snapshots."""

import argparse
import os
import unittest
from pathlib import Path
from unittest.mock import patch

from awd_builder.cli import build_parser

HELP_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "help"


def _collect_helps(parser, prefix, out):
    out[f"{prefix}.txt"] = parser.format_help()
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            for name, sub in action.choices.items():
                _collect_helps(sub, f"{prefix}_{name}", out)


def _normalize_help(text):
    return [" ".join(paragraph.split()) for paragraph in text.replace("\r\n", "\n").split("\n\n")]


class HelpSnapshotTests(unittest.TestCase):
    def test_normalize_help_preserves_content_and_paragraphs(self):
        self.assertEqual(_normalize_help("usage: foo\n  bar\n\noptions:\n"), ["usage: foo bar", "options:"])
        self.assertNotEqual(_normalize_help("usage: foo bar"), _normalize_help("usage: foo baz"))
        self.assertNotEqual(_normalize_help("usage: foo\n\noptions:"), _normalize_help("usage: foo options:"))

    def test_help_matches_baseline(self):
        with patch.dict(
            os.environ,
            {"COLUMNS": "80", "NO_COLOR": "1", "PYTHON_COLORS": "0"},
        ):
            actual = {}
            _collect_helps(build_parser(), "awd-builder", actual)

        expected_files = sorted(p.name for p in HELP_DIR.glob("*.txt"))
        self.assertEqual(sorted(actual.keys()), expected_files)
        for name in expected_files:
            with self.subTest(name=name):
                expected = (HELP_DIR / name).read_text(encoding="utf-8")
                self.assertEqual(
                    _normalize_help(actual[name]),
                    _normalize_help(expected),
                )


if __name__ == "__main__":
    unittest.main()
