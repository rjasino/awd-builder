"""Structural checks: module size, dependency direction, and no private cross-imports."""

import ast
import unittest
from pathlib import Path

SRC_ROOT = Path(__file__).resolve().parents[1] / "src" / "awd_builder"
MAX_CODE_LINES = 400


def _code_line_count(path):
    """Count non-blank, non-comment lines in a Python source file."""
    count = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        count += 1
    return count


def _relative_imports(path):
    """Yield (module_level, target_module, imported_names) for relative imports."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.level >= 1:
            yield node.level, node.module or "", [alias.name for alias in node.names]


class StructureTests(unittest.TestCase):
    def test_no_module_exceeds_max_code_lines(self):
        oversized = []
        for py_file in sorted(SRC_ROOT.rglob("*.py")):
            lines = _code_line_count(py_file)
            if lines > MAX_CODE_LINES:
                oversized.append((py_file.relative_to(SRC_ROOT).as_posix(), lines))
        self.assertEqual(oversized, [], f"oversized modules: {oversized}")

    def test_no_cross_module_private_imports(self):
        violations = []
        for py_file in sorted(SRC_ROOT.rglob("*.py")):
            for _, module, names in _relative_imports(py_file):
                private = [
                    n for n in names
                    if n.startswith("_") and not (n.startswith("__") and n.endswith("__"))
                ]
                if private:
                    violations.append(
                        (py_file.relative_to(SRC_ROOT).as_posix(), module, private)
                    )
        self.assertEqual(violations, [], f"private cross-imports: {violations}")

    def test_core_has_no_sibling_imports(self):
        core_dir = SRC_ROOT / "core"
        if not core_dir.exists():
            self.skipTest("core package not created yet")
        forbidden = {"plan", "sync", "evals", "scaffold", "cli"}
        violations = []
        for py_file in sorted(core_dir.rglob("*.py")):
            for level, module, _ in _relative_imports(py_file):
                top = module.split(".")[0]
                if level >= 2 and top in forbidden:
                    violations.append((py_file.name, module))
        self.assertEqual(violations, [], f"core imports sibling packages: {violations}")


if __name__ == "__main__":
    unittest.main()
