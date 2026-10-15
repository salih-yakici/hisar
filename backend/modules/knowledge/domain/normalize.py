"""Türkçe normalizasyonu (docs/06): atlanırsa arama "sözleşme"yi bulamaz."""
from __future__ import annotations

import re
import unicodedata

# UTF-8 baytlarının Latin-1/cp1252 olarak okunmasıyla oluşan bozulma (eski dokümanlarda sık): "Ã§" → "ç"
_MOJIBAKE = re.compile(r"[ÃÄÅÂ][\x80-\xbf\u0080-ÿŒ-Ÿ‘-›]")
_HYPHEN_BREAK = re.compile(r"(\w)-\n(\w)")
_SPACES = re.compile(r"[ \t  -​  　]+")
_BLANK_LINES = re.compile(r"\n{3,}")


def fix_mojibake(text: str) -> str:
    if not _MOJIBAKE.search(text):
        return text
    for codec in ("cp1252", "latin-1"):
        try:
            fixed = text.encode(codec).decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            continue
        if not _MOJIBAKE.search(fixed):
            return fixed
    return text


def _drop_controls(text: str) -> str:
    return "".join(ch for ch in text if ch in "\n\t" or unicodedata.category(ch)[0] != "C")


def normalize(text: str) -> str:
    text = fix_mojibake(text)
    text = unicodedata.normalize("NFC", text)
    text = _drop_controls(text.replace("\r\n", "\n").replace("\r", "\n"))
    text = _HYPHEN_BREAK.sub(r"\1\2", text)           # sözleş-\nme → sözleşme
    text = "\n".join(_SPACES.sub(" ", line).strip() for line in text.split("\n"))
    return _BLANK_LINES.sub("\n\n", text).strip()


def join_lines(text: str) -> str:
    """Paragraf içi satır sonlarını boşluğa çevirir (PDF satır kırılımları)."""
    return " ".join(part for part in text.split("\n") if part)
