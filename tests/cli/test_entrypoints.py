"""Verify CLI entry points (`awd_builder.cli:main` and `python -m awd_builder`)."""

import subprocess
import sys
import unittest

from awd_builder.cli import main


class EntrypointTests(unittest.TestCase):
    def test_cli_main_help_exits_zero(self):
        with self.assertRaises(SystemExit) as ctx:
            main(["--help"])
        self.assertEqual(ctx.exception.code, 0)

    def test_python_m_awd_builder_help(self):
        result = subprocess.run(
            [sys.executable, "-m", "awd_builder", "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("awd-builder", result.stdout)


if __name__ == "__main__":
    unittest.main()
