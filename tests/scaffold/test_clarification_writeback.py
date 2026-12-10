"""Unit tests for persisting Layer 1 clarifications without mutating binary SOPs."""

import tempfile
import unittest
from pathlib import Path

from awd_builder.core.errors import WorkflowError
from awd_builder.scaffold.interview import review_blueprint
from awd_builder.scaffold.sop_ingest import persist_clarifications


class ClarificationWritebackTests(unittest.TestCase):
    def test_persist_clarifications_keeps_markdown_sop_read_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sop_md = root / "policy.md"
            original = "# Refund Policy\nCheck order age.\n"
            sop_md.write_text(original, encoding="utf-8")
            sources = [{"path": "policy.md", "sha256": "0" * 64, "kind": "text"}]

            updated_sources = persist_clarifications(
                root,
                sources,
                [{"question": "What is the auto-refund limit?", "answer": "$50"}],
            )
            self.assertEqual(sop_md.read_text(encoding="utf-8"), original)
            self.assertEqual(updated_sources, sources)

    def test_review_blueprint_stores_clarifications_in_blueprint_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pdf = root / "hiring-sop.pdf"
            original_bytes = b"%PDF-1.4\n%binary"
            pdf.write_bytes(original_bytes)
            sources = [{"path": "hiring-sop.pdf", "sha256": "0" * 64, "kind": "pdf"}]

            plan = {
                "name": "hiring-flow",
                "sop": {
                    "summary": "Hiring",
                    "trigger": "Req opened",
                    "blueprint_approved": False,
                    "open_questions": ["Who approves senior offers?"],
                    "sources": sources,
                    "steps": [
                        {
                            "id": "endorsement",
                            "title": "Endorsement",
                            "responsibility": "Approve offer.",
                        }
                    ],
                },
            }
            answers = iter(["VP of People", "accept"])
            reviewed = review_blueprint(
                plan,
                input_fn=lambda _: next(answers),
                output_fn=lambda _: None,
                target=root,
            )
            self.assertTrue(reviewed["sop"]["blueprint_approved"])
            self.assertEqual(pdf.read_bytes(), original_bytes)
            self.assertFalse((root / "hiring-sop.clarifications.md").exists())
            self.assertEqual(
                reviewed["sop"]["clarifications"],
                [{"question": "Who approves senior offers?", "answer": "VP of People"}],
            )
            self.assertEqual([s["kind"] for s in reviewed["sop"]["sources"]], ["pdf"])

    def test_rejects_unsafe_source_path_before_writeback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "workspace"
            root.mkdir()
            outside = Path(tmp) / "outside.md"
            outside.write_text("Do not overwrite", encoding="utf-8")
            sources = [{"path": "../outside.md", "sha256": "0" * 64, "kind": "text"}]

            with self.assertRaises(WorkflowError):
                persist_clarifications(
                    root,
                    sources,
                    [{"question": "Question?", "answer": "Answer"}],
                )

            self.assertEqual(outside.read_text(encoding="utf-8"), "Do not overwrite")
            outside.unlink()


if __name__ == "__main__":
    unittest.main()
