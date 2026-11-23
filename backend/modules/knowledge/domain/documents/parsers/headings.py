"""Düz metinde (PDF, TXT) başlık sezgisi: Türkçe sözleşme/yönetmelik yapısı."""
from __future__ import annotations

import re

# BÖLÜM 4 / Bölüm IV / MADDE 12 / Madde 12 – Başlık / 12.3 Alt başlık / EK-1
_PATTERNS = [
    (re.compile(r"^(BÖLÜM|Bölüm|KISIM|Kısım)\s+([0-9]+|[IVXLC]+)\b"), 1),
    (re.compile(r"^(MADDE|Madde)\s+\d+\b"), 2),
    (re.compile(r"^(EK|Ek)[\s-]*\d+\b"), 1),
    (re.compile(r"^\d+\.\d+(\.\d+)*\.?\s+\S"), 3),
]
MAX_HEADING_CHARS = 120
NUMBERED_LEVEL = 3          # `1.2.3` biçimi: düzey noktaların sayısından (2 + nokta)


def heading_level(line: str) -> int | None:
    line = line.strip()
    if not line or len(line) > MAX_HEADING_CHARS:
        return None
    for pattern, level in _PATTERNS:
        if pattern.match(line):
            if level == NUMBERED_LEVEL:
                return 2 + line.split()[0].rstrip(".").count(".")
            return level
    return None
