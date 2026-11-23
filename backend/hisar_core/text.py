"""Ad → kısa ad (URL'de ve kayıtta kullanılan, ASCII): Türkçe harfler sadeleşir. Kural sahipleri (asistan,
bağlantı) uzunluk ve ayrılmış adları kendileri uygular."""
from __future__ import annotations

import re
import unicodedata

_TR = str.maketrans({"ç": "c", "ğ": "g", "ı": "i", "İ": "i", "ö": "o", "ş": "s", "ü": "u",
                     "Ç": "c", "Ğ": "g", "Ö": "o", "Ş": "s", "Ü": "u", "â": "a", "î": "i", "û": "u"})

ASCII_SPACE, ASCII_DEL = 0x20, 0x7F     # altı C0 kontrol karakteri; DEL de kontrol


def has_control_chars(text: str) -> bool:
    """C0 kontrol karakteri ya da DEL (başlık / yol enjeksiyonu: CR, LF, NUL …)."""
    return any(ord(c) < ASCII_SPACE or ord(c) == ASCII_DEL for c in text)


def slugify(name: str) -> str:
    text = unicodedata.normalize("NFKD", name.translate(_TR)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")
