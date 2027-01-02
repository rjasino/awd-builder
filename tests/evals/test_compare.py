import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from awd_builder.core.errors import WorkflowError
from awd_builder.evals.compare import (
    build_comparison_matrix,
    format_comparison_markdown,
    load_saved_runs,
)


def _write_run(path: Path, *, harness: str, model=None, version=2, evals_sha="abc", components=None, results=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    if results is None:
        results = [
            {
                "id": "case-1",
                "expected": "skill/triage",
                "route": "skill/triage",
                "actual": "skill/triage",
                "passed": True,
                "gate_passed": True,
                "trials": 3,
                "passed_count": 3,
                "pass_rate": 1.0,
                "detection_source": "trace",
            }
        ]
    payload = {
        "format": "awd-builder-routing-eval-results",
        "version": version,
        "run_at": "2027-01-02T10:00:00Z",
        "workflow": "sample",
        "tool": "opencode",
        "harnesses": ["opencode", "claude-code"],
        "eval_set": "frozen",
        "eval_harness": harness,
        "model": model,
        "evals_sha256": evals_sha,
        "components": components if components is not None else {},
        "trials": 3 if version >= 2 else 1,
        "summary": {
            "total": len(results),
            "passed": sum(1 for r in results if r["passed"]),
            "failed": sum(1 for r in results if not r["passed"]),
            "gate_passed": all(r["passed"] for r in results),
        },
        "results": results,
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


class CompareTests(unittest.TestCase):
    def test_load_saved_runs_and_matrix_includes_legacy_and_flags_stale(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            evals_file = root / "evals" / "routing.yaml"
            evals_file.parent.mkdir(parents=True, exist_ok=True)
            evals_file.write_text("cases: []\n", encoding="utf-8")
            current_sha = hashlib.sha256(evals_file.read_bytes()).hexdigest()

            _write_run(
                root / "evals" / "results" / "opencode.json",
                harness="opencode",
                model="model-a",
                version=2,
                evals_sha=current_sha,
            )
            _write_run(
                root / "evals" / "results.json",
                harness="claude-code",
                model=None,
                version=1,
                evals_sha="old-sha",
                results=[
                    {
                        "id": "case-1",
                        "expected": "skill/triage",
                        "actual": "none",
                        "passed": False,
                    }
                ],
            )

            runs = load_saved_runs(root, eval_set="frozen")
            self.assertEqual(len(runs), 2)
            matrix = build_comparison_matrix(
                root,
                runs,
                evals_sha256=current_sha,
                current_components={},
            )
            self.assertEqual(len(matrix["columns"]), 2)
            by_harness = {col["harness"]: col for col in matrix["columns"]}
            self.assertFalse(by_harness["opencode"]["stale"])
            self.assertTrue(by_harness["claude-code"]["stale"])
            self.assertTrue(any("eval file" in r for r in by_harness["claude-code"]["stale_reasons"]))

            md = format_comparison_markdown(matrix)
            self.assertIn("opencode", md)
            self.assertIn("claude-code", md)
            self.assertIn("STALE", md)
            self.assertIn("skill/triage", md)

    def test_load_saved_runs_raises_when_none_found(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(WorkflowError):
                load_saved_runs(root, eval_set="frozen")


if __name__ == "__main__":
    unittest.main()
