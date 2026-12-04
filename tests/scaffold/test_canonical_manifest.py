"""Unit tests for canonical-manifest.json digest tracking and customization protection."""

import hashlib
import tempfile
import unittest
from pathlib import Path

from awd_builder.core.constants import CANONICAL_MANIFEST
from awd_builder.core.errors import WorkflowError
from awd_builder.scaffold.manifest import (
    check_canonical_status,
    load_canonical_manifest,
    record_canonical_file,
    save_canonical_manifest,
    unified_diff_text,
)


class CanonicalManifestTests(unittest.TestCase):
    def test_empty_manifest_when_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest = load_canonical_manifest(Path(tmp))
            self.assertEqual(manifest, {"version": 1, "files": {}})

    def test_rejects_unsafe_manifest_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest_path = root / CANONICAL_MANIFEST
            manifest_path.parent.mkdir(parents=True, exist_ok=True)
            manifest_path.write_text('{"version": 1, "files": {"../outside.md": {}}}', encoding="utf-8")
            with self.assertRaises(WorkflowError):
                load_canonical_manifest(root)

    def test_record_and_detect_manual_customization(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rel = ".awd-builder/canonical/agents/triage.md"
            file_path = root / rel
            file_path.parent.mkdir(parents=True, exist_ok=True)
            original = "---\nname: triage\n---\nOriginal body\n"
            file_path.write_text(original, encoding="utf-8")

            manifest = load_canonical_manifest(root)
            record_canonical_file(
                manifest,
                rel,
                file_path.read_bytes(),
                origin="generated",
                sop_steps=["triage-step"],
            )
            save_canonical_manifest(root, manifest)

            loaded = load_canonical_manifest(root)
            self.assertEqual(
                loaded["files"][rel]["sha256"],
                hashlib.sha256(file_path.read_bytes()).hexdigest(),
            )
            self.assertEqual(loaded["files"][rel]["sop_steps"], ["triage-step"])
            self.assertEqual(check_canonical_status(root, loaded, rel), "unchanged")

            # Simulate manual customization
            edited = "---\nname: triage\n---\nCustom domain rule\n"
            file_path.write_text(edited, encoding="utf-8")
            self.assertEqual(check_canonical_status(root, loaded, rel), "customized")

            diff = unified_diff_text(edited, "---\nname: triage\n---\nRegenerated\n", rel)
            self.assertIn("-Custom domain rule", diff)
            self.assertIn("+Regenerated", diff)


if __name__ == "__main__":
    unittest.main()
