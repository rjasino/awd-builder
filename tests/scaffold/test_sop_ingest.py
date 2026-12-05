"""Unit tests for multi-format Layer 1 SOP ingestion (text, docx, pdf, images)."""

import io
import tempfile
import unittest
import zipfile
from pathlib import Path

from awd_builder.core.errors import WorkflowError
from awd_builder.scaffold.sop_ingest import check_multimodal_support, ingest_sop_files


def _make_docx(path: Path, paragraphs: list[str]) -> None:
    body = "".join(f"<w:p><w:r><w:t>{text}</w:t></w:r></w:p>" for text in paragraphs)
    xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{body}</w:body></w:document>"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("word/document.xml", xml)
    path.write_bytes(buf.getvalue())


class SopIngestTests(unittest.TestCase):
    def test_ingest_text_docx_and_image_together(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            md = root / "policy.md"
            md.write_text("# Policy\nAll requests need an ID.", encoding="utf-8")
            docx = root / "exceptions.docx"
            _make_docx(docx, ["Exception: VIP customers escalate to Lead."])
            png = root / "flowchart.png"
            png.write_bytes(b"\x89PNG\r\n\x1a\nfake-image-bytes")

            ingested = ingest_sop_files([md, docx, png], target=root)
            self.assertEqual([s["kind"] for s in ingested["sources"]], ["text", "docx", "image"])
            self.assertIn("All requests need an ID.", ingested["extracted_text"])
            self.assertIn("VIP customers escalate to Lead.", ingested["extracted_text"])
            self.assertEqual(len(ingested["binary_refs"]), 1)
            self.assertEqual(ingested["binary_refs"][0]["path"], "flowchart.png")

    def test_rejects_empty_or_corrupt_docx_or_missing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(WorkflowError):
                ingest_sop_files([root / "missing.md"], target=root)

            empty = root / "empty.md"
            empty.write_text("   \n", encoding="utf-8")
            with self.assertRaises(WorkflowError):
                ingest_sop_files([empty], target=root)

            bad_docx = root / "corrupt.docx"
            bad_docx.write_bytes(b"not-a-zip")
            with self.assertRaises(WorkflowError):
                ingest_sop_files([bad_docx], target=root)

    def test_rejects_sop_file_outside_workspace(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside_tmp:
            root = Path(tmp)
            outside = Path(outside_tmp) / "policy.md"
            outside.write_text("Private policy", encoding="utf-8")

            with self.assertRaisesRegex(WorkflowError, "inside the project workspace"):
                ingest_sop_files([outside], target=root)

    def test_multimodal_warning_when_generator_lacks_support(self):
        ingested = {
            "sources": [{"path": "flow.pdf", "sha256": "a" * 64, "kind": "pdf"}],
            "extracted_text": "",
            "binary_refs": [{"path": "flow.pdf", "sha256": "a" * 64, "kind": "pdf"}],
        }
        self.assertEqual(check_multimodal_support("claude-code", ingested), [])
        warnings = check_multimodal_support("cursor", ingested)
        self.assertEqual(len(warnings), 1)
        self.assertIn("flow.pdf", warnings[0])


if __name__ == "__main__":
    unittest.main()
