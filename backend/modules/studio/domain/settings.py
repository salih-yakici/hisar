"""Genel asistan (ADR-037) ve kurum talimatı (docs/19 §3.1): talimat metni kuralı. Kayıt tipleri sözleşmede."""
from __future__ import annotations

from hisar_core.errors import AppError

INSTRUCTIONS_MAX = 4000


def clean_instructions(text: str | None) -> str:
    text = (text or "").strip()
    if len(text) > INSTRUCTIONS_MAX:
        raise AppError("validation_error", 422, f"Talimat en fazla {INSTRUCTIONS_MAX} karakter")
    return text
