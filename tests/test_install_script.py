import importlib.util
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import call, patch

SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "install.py"


def _load_install_module():
    spec = importlib.util.spec_from_file_location("awd_install_script", SCRIPT_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class InstallScriptTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = _load_install_module()

    def test_source_version_reads_version_from_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            version_file = Path(tmp) / "__init__.py"
            version_file.write_text('__version__ = "1.2.3"\n', encoding="utf-8")
            with patch.object(self.mod, "VERSION_FILE", version_file):
                self.assertEqual(self.mod.source_version(), "1.2.3")

    def test_source_version_exits_when_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            version_file = Path(tmp) / "__init__.py"
            version_file.write_text("VALUE = 1\n", encoding="utf-8")
            with patch.object(self.mod, "VERSION_FILE", version_file):
                with self.assertRaises(SystemExit):
                    self.mod.source_version()

    def test_installed_version_parses_pipx_json_or_returns_none(self):
        installed_payload = json.dumps({
            "venvs": {
                "awd-builder": {
                    "metadata": {"main_package": {"package_version": "0.5.4"}}
                }
            }
        })
        with patch.object(
            self.mod.subprocess,
            "run",
            return_value=SimpleNamespace(stdout=installed_payload),
        ):
            self.assertEqual(self.mod.installed_version(), "0.5.4")

        with patch.object(
            self.mod.subprocess,
            "run",
            return_value=SimpleNamespace(stdout=json.dumps({"venvs": {}})),
        ):
            self.assertIsNone(self.mod.installed_version())

    def test_main_noop_when_version_matches(self):
        with patch.object(self.mod, "source_version", return_value="0.5.4"), \
                patch.object(self.mod, "installed_version", return_value="0.5.4"), \
                patch.object(self.mod.subprocess, "run") as run, \
                redirect_stdout(StringIO()) as output:
            code = self.mod.main()

        self.assertEqual(code, 0)
        self.assertIn("already installed", output.getvalue())
        run.assert_not_called()

    def test_main_installs_when_missing(self):
        with patch.object(self.mod, "source_version", return_value="0.5.4"), \
                patch.object(self.mod, "installed_version", return_value=None), \
                patch.object(self.mod.subprocess, "run") as run, \
                redirect_stdout(StringIO()):
            code = self.mod.main()

        self.assertEqual(code, 0)
        run.assert_called_once_with(["pipx", "install", str(self.mod.ROOT)], check=True)

    def test_main_upgrades_when_version_changes(self):
        with patch.object(self.mod, "source_version", return_value="0.6.0"), \
                patch.object(self.mod, "installed_version", return_value="0.5.4"), \
                patch.object(self.mod.subprocess, "run") as run, \
                redirect_stdout(StringIO()):
            code = self.mod.main()

        self.assertEqual(code, 0)
        self.assertEqual(
            [call.args[0] for call in run.call_args_list],
            [
                ["pipx", "uninstall", "awd-builder"],
                ["pipx", "install", str(self.mod.ROOT)],
            ],
        )


if __name__ == "__main__":
    unittest.main()
