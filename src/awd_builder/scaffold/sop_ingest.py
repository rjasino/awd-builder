"""Multi-format Layer 1 SOP ingestion without heavy runtime dependencies."""

from __future__ import annotations

import hashlib
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any, Iterable

from ..core.constants import HARNESS_CAPABILITIES
from ..core.errors import WorkflowError

_TEXT_SUFFIXES = {".md", ".markdown", ".txt", ".rst"}
_DOCX_SUFFIXES = {".docx"}
_PDF_SUFFIXES = {".pdf"}
_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}
_WORD_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _detect_kind(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in _TEXT_SUFFIXES:
        return "text"
    if suffix in _DOCX_SUFFIXES:
        return "docx"
    if suffix in _PDF_SUFFIXES:
        return "pdf"
    if suffix in _IMAGE_SUFFIXES:
        return "image"
    raise WorkflowError(
        f"unsupported SOP file format '{path.suffix}' for {path} "
        "(supported: .md, .txt, .rst, .docx, .pdf, .png, .jpg, .jpeg, .webp)"
    )


def _extract_docx_text(path: Path) -> str:
    try:
        with zipfile.ZipFile(path, "r") as zf:
            xml_bytes = zf.read("word/document.xml")
    except (OSError, KeyError, zipfile.BadZipFile) as error:
        raise WorkflowError(f"could not read .docx SOP file '{path}': {error}") from error

    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as error:
        raise WorkflowError(f"corrupt XML in .docx SOP file '{path}': {error}") from error

    paragraphs = []
    for para in root.iter(f"{_WORD_NS}p"):
        runs = [node.text for node in para.iter(f"{_WORD_NS}t") if node.text]
        line = "".join(runs).strip()
        if line:
            paragraphs.append(line)
    return "\n".join(paragraphs)


def _relative_source_path(path: Path, target: Path | str | None) -> str:
    if target is not None:
        try:
            return path.resolve().relative_to(Path(target).resolve()).as_posix()
        except ValueError as error:
            raise WorkflowError(
                f"SOP file must be inside the project workspace '{target}': {path}"
            ) from error
    return path.name


def _safe_source_destination(root: Path, relative: str) -> Path:
    portable = relative.replace("\\", "/") if isinstance(relative, str) else ""
    posix_path = PurePosixPath(portable)
    windows_path = PureWindowsPath(relative) if isinstance(relative, str) else PureWindowsPath()
    if (
        not portable.strip()
        or posix_path.is_absolute()
        or windows_path.is_absolute()
        or windows_path.drive
        or ".." in Path(portable).parts
    ):
        raise WorkflowError(f"unsafe SOP source path: {relative!r}")
    destination = root / Path(*posix_path.parts)
    if not destination.resolve().is_relative_to(root.resolve()):
        raise WorkflowError(f"unsafe SOP source path: {relative!r}")
    return destination


def ingest_sop_files(
    paths: Iterable[Path | str],
    *,
    target: Path | str | None = None,
) -> dict[str, Any]:
    """Ingest one or more Layer 1 SOP files into extracted text, binary refs, and SHA-256 records."""
    sources: list[dict[str, str]] = []
    text_chunks: list[str] = []
    binary_refs: list[dict[str, str]] = []

    for raw_path in paths:
        path = Path(raw_path)
        if not path.is_file():
            raise WorkflowError(f"SOP file not found: {raw_path}")
        raw_bytes = path.read_bytes()
        if not raw_bytes:
            raise WorkflowError(f"SOP file is empty: {raw_path}")

        kind = _detect_kind(path)
        rel_path = _relative_source_path(path, target)
        sha256 = hashlib.sha256(raw_bytes).hexdigest()
        record = {"path": rel_path, "sha256": sha256, "kind": kind}

        if kind == "text":
            try:
                text = raw_bytes.decode("utf-8").strip()
            except UnicodeDecodeError as error:
                raise WorkflowError(f"SOP file '{raw_path}' is not valid UTF-8: {error}") from error
            if not text:
                raise WorkflowError(f"SOP file is empty: {raw_path}")
            text_chunks.append(f"### Source: {rel_path}\n{text}")
        elif kind == "docx":
            text = _extract_docx_text(path).strip()
            if not text:
                raise WorkflowError(f".docx SOP file contains no readable text: {raw_path}")
            text_chunks.append(f"### Source: {rel_path} (.docx)\n{text}")
        else:
            binary_refs.append(record)

        sources.append(record)

    return {
        "sources": sources,
        "extracted_text": "\n\n".join(text_chunks),
        "binary_refs": binary_refs,
    }


def check_multimodal_support(generator: str, ingested: dict[str, Any]) -> list[str]:
    """Return warnings when binary/image SOPs are used with a non-multimodal generator."""
    binary_refs = ingested.get("binary_refs") or []
    if not binary_refs:
        return []
    level = (HARNESS_CAPABILITIES.get(generator) or {}).get("multimodal_sop", "unsupported")
    if level == "native":
        return []
    return [
        f"generator '{generator}' does not natively inspect binary/image SOP '{ref['path']}' ({ref['kind']})"
        for ref in binary_refs
    ]


def persist_clarifications(
    target: Path | str,
    sources: list[dict[str, str]],
    clarifications: list[dict[str, str]],
) -> list[dict[str, str]]:
    """Persist resolved clarifications to Layer 1 without mutating binary SOPs."""
    if not clarifications or not sources:
        return list(sources)

    root = Path(target)
    updated = [dict(entry) for entry in sources]
    for entry in updated:
        _safe_source_destination(root, entry.get("path"))
    text_entry = next((e for e in updated if e.get("kind") == "text"), None)

    qa_lines = ["", "## Clarifications", ""]
    for item in clarifications:
        qa_lines.append(f"- **Q:** {item['question']}")
        qa_lines.append(f"  **A:** {item['answer']}")
    block = "\n".join(qa_lines) + "\n"

    if text_entry is not None:
        dest = _safe_source_destination(root, text_entry["path"])
        existing = dest.read_text(encoding="utf-8") if dest.is_file() else ""
        if "## Clarifications" in existing:
            qa_only = "\n".join(qa_lines[3:]) + "\n"
            new_text = existing.rstrip() + "\n" + qa_only
        else:
            new_text = existing.rstrip() + "\n" + block
        dest.write_text(new_text, encoding="utf-8")
        text_entry["sha256"] = hashlib.sha256(dest.read_bytes()).hexdigest()
        return updated

    # Binary primary SOP (.docx, .pdf, image): write to companion .clarifications.md.
    existing_comp = next((e for e in updated if e.get("kind") == "clarifications"), None)
    if existing_comp is not None:
        comp_rel = existing_comp["path"]
        dest = _safe_source_destination(root, comp_rel)
    else:
        primary_path = Path(updated[0]["path"])
        comp_path = primary_path.with_name(f"{primary_path.stem}.clarifications.md")
        comp_rel = comp_path.as_posix()
        dest = _safe_source_destination(root, comp_rel)

    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_file():
        existing = dest.read_text(encoding="utf-8")
        qa_only = "\n".join(qa_lines[3:]) + "\n"
        dest.write_text(existing.rstrip() + "\n" + qa_only, encoding="utf-8")
    else:
        dest.write_text(f"# SOP Clarifications\n{block}", encoding="utf-8")

    sha = hashlib.sha256(dest.read_bytes()).hexdigest()
    if existing_comp is not None:
        existing_comp["sha256"] = sha
    else:
        updated.append({"path": comp_rel, "sha256": sha, "kind": "clarifications"})
    return updated
