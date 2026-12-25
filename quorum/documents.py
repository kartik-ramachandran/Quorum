"""Attached documents, turned into text on this computer so every provider (local models too) can read them.

PDF (pypdf), Word .docx (read straight from its XML), and text formats: plain text, Markdown, CSV, JSON, XML,
HTML, YAML and source code. The text then travels to the models fenced as data, never as instructions."""

from __future__ import annotations

import base64
import binascii
import io
import re
import zipfile
from pathlib import PurePath
from xml.etree import ElementTree

MAX_FILES = 5
MAX_BYTES = 10 * 1024 * 1024          # per file
MAX_CHARS = 120_000                   # text kept per file (about 30k tokens)
TEXT = {".txt", ".md", ".markdown", ".csv", ".tsv", ".json", ".jsonl", ".xml", ".html", ".htm", ".yaml", ".yml", ".toml", ".ini",
        ".log", ".rst", ".tex", ".py", ".js", ".jsx", ".ts", ".tsx", ".java", ".kt", ".go", ".rs", ".c", ".h", ".cpp", ".hpp", ".cs",
        ".rb", ".php", ".swift", ".sql", ".sh", ".ps1", ".css", ".scss", ".vue", ".svelte", ".r", ".m", ".scala", ".dart", ".lua"}
ACCEPT = sorted(TEXT | {".pdf", ".docx"})


class DocumentError(ValueError):
    """The file can't be used: the message says why, in words a person can act on."""


def _decode(data: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-16"):
        try:
            text = data.decode(encoding)
            if "\x00" not in text:
                return text
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1")


def _pdf(data: bytes) -> str:
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError

    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise DocumentError("is password-protected")
        pages = [(page.extract_text() or "").strip() for page in reader.pages]
    except PdfReadError as exc:
        raise DocumentError("isn't a readable PDF") from exc
    text = "\n\n".join(f"[Page {i}]\n{p}" for i, p in enumerate(pages, 1) if p)
    if not text.strip():
        raise DocumentError("has no text to read (it may be a scan)")
    return text


W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _docx(data: bytes) -> str:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            info = z.getinfo("word/document.xml")
            if info.file_size > 60 * 1024 * 1024:
                raise DocumentError("is too large to read")
            root = ElementTree.fromstring(z.read(info))
    except (zipfile.BadZipFile, KeyError, ElementTree.ParseError) as exc:
        raise DocumentError("isn't a readable Word document") from exc
    paragraphs = []
    for p in root.iter(f"{W}p"):
        parts = []
        for node in p.iter():
            if node.tag == f"{W}t" and node.text:
                parts.append(node.text)
            elif node.tag == f"{W}tab":
                parts.append("\t")
            elif node.tag in (f"{W}br", f"{W}cr"):
                parts.append("\n")
        paragraphs.append("".join(parts))
    text = "\n".join(paragraphs).strip()
    if not text:
        raise DocumentError("has no text to read")
    return text


def read(name: str, data_b64: str) -> dict:
    """One attachment: its name, kind, size and text (cut to MAX_CHARS, flagged when cut)."""
    name = PurePath(str(name or "document")).name[:200] or "document"
    ext = PurePath(name).suffix.lower()
    try:
        data = base64.b64decode(data_b64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise DocumentError(f"{name}: the upload was damaged") from exc
    if len(data) > MAX_BYTES:
        raise DocumentError(f"{name}: larger than {MAX_BYTES // (1024 * 1024)} MB")
    try:
        if ext == ".pdf":
            text, kind = _pdf(data), "pdf"
        elif ext == ".docx":
            text, kind = _docx(data), "word"
        elif ext in TEXT:
            text, kind = _decode(data), "text"
        else:
            raise DocumentError(f"isn't a kind Quorum can read (try PDF, Word, text, Markdown, CSV, JSON or code)")
    except DocumentError as exc:
        raise DocumentError(f"{name} {exc}") from None
    text = re.sub(r"[ \t]+\n", "\n", text).strip()
    truncated = len(text) > MAX_CHARS
    return {"name": name, "kind": kind, "bytes": len(data), "chars": min(len(text), MAX_CHARS),
            "truncated": truncated, "text": text[:MAX_CHARS]}


def meta(doc: dict) -> dict:
    """What the browser sees: everything but the text."""
    return {k: v for k, v in doc.items() if k != "text"}
