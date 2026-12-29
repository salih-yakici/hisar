"""Genel asistan (ADR-037) ve kurum talimatı (docs/19 §3.1): talimat metni kuralı ve görüşme sesi kimliğinin saklanan
biçimi (GSS); genel asistanın adı (IKK). Kayıt tipleri sözleşmede."""
from __future__ import annotations

from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.text import clean_text, has_unsafe_chars

INSTRUCTIONS_MAX = 4000
GENERAL_NAME_MAX = 40


def clean_instructions(text: str | None) -> str:
    text = (text or "").strip()
    if len(text) > INSTRUCTIONS_MAX:
        raise AppError("validation_error", 422, f"Talimat en fazla {INSTRUCTIONS_MAX} karakter")
    return text


def clean_general_name(raw: str) -> str:
    """Kurumun genel asistana verdiği ad (IKK): 1–40 karakter, görünmeyen karakter yok."""
    name = clean_text(raw, GENERAL_NAME_MAX, "Ad", min_len=1)
    if has_unsafe_chars(name):
        raise AppError("validation_error", 422, "Adda görünmeyen karakter var", [{"field": "name", "issue": "invalid"}])
    return name


def canonical_voice(voice: str) -> str:
    """Görüşme sesinin saklanan biçimi (GSS): kurum sesi kimliği kanonik UUID (küçük harf, tireli; büyük harf,
    tiresiz, `{…}`, `urn:uuid:` biçimleri bu biçime çevrilir), hazır ses adı aynen. Bilet ve ses listesi kanonik
    kimlikle karşılaştırır; ayar ekranı ile görüşme aynı sesi görür."""
    try:
        return str(UUID(voice))
    except ValueError:
        return voice
