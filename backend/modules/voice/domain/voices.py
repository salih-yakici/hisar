"""Ses kataloğu (ADR-088): `catalog/voices/*.yaml`. Her ses bir model ailesine aittir; modeldeki adı
(`engine_voice`) dışarı verilmez. Saf ayrıştırma ve doğrulama."""
from __future__ import annotations

import re
from dataclasses import dataclass

from modules.voice.contract import DEFAULT_VOICE, VOICE_TAGS, Voice

_ID = re.compile(r"[a-z0-9][a-z0-9_-]{1,39}")


class VoiceCatalogError(ValueError):
    pass


@dataclass(frozen=True)
class CatalogVoice:
    voice: Voice
    family: str
    engine_voice: str


def parse_voices(items: list[tuple[str, dict]]) -> list[CatalogVoice]:
    """(dosya adı, YAML) listesi → sesler. Bozuk kayıt yapılandırma hatasıdır (süreç açılmaz)."""
    out: dict[str, CatalogVoice] = {}
    for source, raw in items:
        sid = str(raw.get("id", ""))
        if not _ID.fullmatch(sid) or sid in out:
            raise VoiceCatalogError(f"{source}: id küçük harf/rakam, tekil olmalı: {sid!r}")
        tags = tuple(raw.get("tags") or ())
        if not tags or any(t not in VOICE_TAGS for t in tags):
            raise VoiceCatalogError(f"{source}: tags {VOICE_TAGS} içinden en az biri olmalı")
        for field in ("name", "family", "engine_voice", "language"):
            if not isinstance(raw.get(field), str) or not raw[field].strip():
                raise VoiceCatalogError(f"{source}: {field} gerekli")
        voice = Voice(sid, raw["name"].strip(), str(raw.get("description") or "").strip(), tags, raw["language"])
        out[sid] = CatalogVoice(voice, raw["family"], raw["engine_voice"])
    return list(out.values())


def for_family(voices: list[CatalogVoice], family: str) -> dict[str, CatalogVoice]:
    """TTS modelinin ailesindeki sesler; varsayılan ses yoksa katalog eksiktir."""
    found = {v.voice.id: v for v in voices if v.family == family}
    if DEFAULT_VOICE not in found:
        raise VoiceCatalogError(f"'{family}' ailesi için '{DEFAULT_VOICE}' sesi katalogda yok (catalog/voices)")
    return found
