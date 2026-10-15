"""Ad → kısa ad (URL'de ve kayıtta kullanılan, ASCII): Türkçe harfler sadeleşir. Kural sahipleri (asistan,
bağlantı) uzunluk ve ayrılmış adları kendileri uygular."""
from __future__ import annotations

import re
import unicodedata

_TR = str.maketrans({"ç": "c", "ğ": "g", "ı": "i", "İ": "i", "ö": "o", "ş": "s", "ü": "u",
                     "Ç": "c", "Ğ": "g", "Ö": "o", "Ş": "s", "Ü": "u", "â": "a", "î": "i", "û": "u"})


def slugify(name: str) -> str:
    text = unicodedata.normalize("NFKD", name.translate(_TR)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")
