"""Kurumun saat dilimi (DZ3 A5, ANAYASA §7.15): IANA adı doğrulaması. Saf; zoneinfo standart kütüphanede."""
from __future__ import annotations

from functools import cache
from zoneinfo import available_timezones

from hisar_core.errors import AppError


@cache
def _names() -> frozenset[str]:
    return frozenset(available_timezones())


def clean_timezone(raw: str | None) -> str | None:
    """Boşluklar atılır; boş → None (kurulum varsayılanına döner). IANA'da olmayan ad → validation_error."""
    name = (raw or "").strip()
    if not name:
        return None
    if name not in _names():
        raise AppError("validation_error", 422, "Saat dilimi IANA adı olmalı (Bölge/Şehir)",
                       details=[{"field": "timezone", "issue": "IANA adı değil"}])
    return name


def timezone_names() -> list[str]:
    """Seçicide gösterilecek adlar (sıralı)."""
    return sorted(_names())
