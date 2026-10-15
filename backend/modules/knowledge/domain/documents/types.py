"""Doküman türü tespiti (ADR-017 md. 3): uzantı VE içerik imzası birlikte.

Tarayıcının bildirdiği MIME türüne güvenilmez. Uzantı ile içerik uyuşmazsa (ör. .pdf adlı
zip) tür tespit edilmez → yükleme reddedilir.
"""
from __future__ import annotations

import zipfile
from enum import StrEnum
from typing import BinaryIO


class DocType(StrEnum):
    PDF = "pdf"
    DOCX = "docx"
    XLSX = "xlsx"
    PPTX = "pptx"
    HTML = "html"
    MARKDOWN = "md"
    TEXT = "txt"


MIME = {
    DocType.PDF: "application/pdf",
    DocType.DOCX: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    DocType.XLSX: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    DocType.PPTX: "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    DocType.HTML: "text/html",
    DocType.MARKDOWN: "text/markdown",
    DocType.TEXT: "text/plain",
}

_BY_EXTENSION = {
    ".pdf": DocType.PDF, ".docx": DocType.DOCX, ".xlsx": DocType.XLSX, ".pptx": DocType.PPTX,
    ".html": DocType.HTML, ".htm": DocType.HTML, ".md": DocType.MARKDOWN, ".markdown": DocType.MARKDOWN,
    ".txt": DocType.TEXT,
}
# OOXML: zip içinde [Content_Types].xml ve türe özgü kök klasör
_OOXML_ROOT = {DocType.DOCX: "word/", DocType.XLSX: "xl/", DocType.PPTX: "ppt/"}
_TEXT_SNIFF_BYTES = 8192


def _extension(filename: str) -> str:
    name = filename.rsplit("/", 1)[-1].rsplit("\\", 1)[-1].lower()
    return name[name.rfind("."):] if "." in name else ""


def _is_ooxml(file: BinaryIO, root: str) -> bool:
    try:
        with zipfile.ZipFile(file) as z:
            names = z.namelist()
    except (zipfile.BadZipFile, OSError):
        return False
    return "[Content_Types].xml" in names and any(n.startswith(root) for n in names)


def _looks_like_text(head: bytes) -> bool:
    if b"\x00" in head:
        return False
    try:
        head.decode("utf-8")
        return True
    except UnicodeDecodeError as exc:
        # Sınırda kesilmiş çok baytlı karakter metin olmadığı anlamına gelmez
        return exc.start >= len(head) - 3


def detect(filename: str, file: BinaryIO) -> DocType | None:
    """Dosya nesnesi aranabilir olmalı; okuma sonrası başa sarılır."""
    expected = _BY_EXTENSION.get(_extension(filename))
    if expected is None:
        return None
    try:
        file.seek(0)
        head = file.read(_TEXT_SNIFF_BYTES)
        if expected is DocType.PDF:
            ok = head.startswith(b"%PDF-")
        elif expected in _OOXML_ROOT:
            file.seek(0)
            ok = head.startswith(b"PK\x03\x04") and _is_ooxml(file, _OOXML_ROOT[expected])
        else:
            ok = _looks_like_text(head) and not head.startswith((b"%PDF-", b"PK\x03\x04"))
    finally:
        file.seek(0)
    return expected if ok else None
