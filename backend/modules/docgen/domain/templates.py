"""Kurum sunum şablonu kayıt kuralları (SM): görünen ad. Dosyanın kendisinin kuralları docgen-service'te (adım 6)."""
from __future__ import annotations

from hisar_core.errors import AppError

NAME_MAX = 120          # göç 0121 CHECK'iyle aynı
TEMPLATE_TOO_LARGE = ("template_too_large", 413, "Şablon dosyası boyut sınırını aşıyor")   # uç, servis, docgen-service


def clean_name(name: str) -> str:
    """Boşluklar sadeleşir; 1–`NAME_MAX` karakter."""
    cleaned = " ".join(name.split())
    if not 1 <= len(cleaned) <= NAME_MAX:
        raise AppError("validation_error", 422, f"Şablon adı 1–{NAME_MAX} karakter olmalı",
                       [{"field": "name", "issue": "length"}])
    return cleaned
