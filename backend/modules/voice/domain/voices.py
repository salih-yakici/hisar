"""Ses kataloğu (ADR-088): `catalog/voices/*.yaml`. Her ses bir model ailesine aittir; modeldeki adı
(`engine_voice`) dışarı verilmez. Saf ayrıştırma ve doğrulama.

Hazır ses (SES S4, TL 2026-11-09): `sample` verilmişse sesin örnek kaydı katalogdadır (`catalog/voices/samples/`,
yapay — ses tasarımıyla üretilmiş ya da rızası alınmış kayıt); ilk kullanımda modelin ses kayıt defterine
`engine_voice` adıyla yüklenir (kurum sesleriyle aynı yol). Kayıt defteri olmayan kurulumda bu sesler listelenmez."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from modules.voice.contract import DEFAULT_VOICE, VOICE_GENDERS, VOICE_TAGS, Voice, VoiceGender, VoiceTag

_ID = re.compile(r"[a-z0-9][a-z0-9_-]{1,39}")
_SAMPLE = re.compile(r"samples/[a-z0-9][a-z0-9_-]{0,59}\.wav")
_ENGINE = re.compile(r"[a-z0-9][a-z0-9_-]{1,62}")


# Geçiş kodu (ANAYASA §15 madde 35, ADR-099 madde 4; DZ6): dış istekteki eski ses kimliği bir sürüm eşanlamlı. Tek
# sözlük; yanıtlar, saklanan veri ve iç kod yalnızca yeni kimliği kullanır. Kaldırma koşulu: sunucu SON'lu sürümle
# güncellendikten sonraki ilk plan (docs/planlar/SON.md › İleride) bu sözlüğü, `voice_id`'yi ve testini siler.
LEGACY_VOICE_IDS = {"varsayilan": DEFAULT_VOICE}

# Sesin örnek cümlesi: ses tasarlamada adayların seslendirdiği sabit metin
SAMPLE_TEXT = ("Merhaba, size nasıl yardımcı olabilirim? Talebinizi dinliyorum; gerekirse sizi hemen ilgili ekibe "
               "aktarabilirim. Bugün hava çok güzel, toplantımız saat üçte başlayacak.")


def voice_id(requested: str) -> str:
    """İstekteki ses kimliği → bugünkü kimlik (eski kimlik eşanlamlı; öteki kimlikler aynen)."""
    return LEGACY_VOICE_IDS.get(requested, requested)


class VoiceCatalogError(ValueError):
    pass


@dataclass(frozen=True)
class CatalogVoice:
    voice: Voice
    family: str
    engine_voice: str
    sample: str | None = None                # katalog klasörüne göre yol (samples/<ad>.wav)
    sample_audio: bytes | None = None        # yükleyici doldurur (yaml_voices)


def parse_voices(items: list[tuple[str, dict[str, Any]]]) -> list[CatalogVoice]:
    """(dosya adı, YAML) listesi → sesler. Bozuk kayıt yapılandırma hatasıdır (süreç açılmaz)."""
    out: dict[str, CatalogVoice] = {}
    for source, raw in items:
        sid = str(raw.get("id", ""))
        if not _ID.fullmatch(sid) or sid in out:
            raise VoiceCatalogError(f"{source}: id küçük harf/rakam, tekil olmalı: {sid!r}")
        tags = tuple(str(t) for t in raw.get("tags") or ())
        if not tags or any(t not in VOICE_TAGS for t in tags):
            raise VoiceCatalogError(f"{source}: tags {VOICE_TAGS} içinden en az biri olmalı")
        for field in ("name", "family", "engine_voice", "language"):
            if not isinstance(raw.get(field), str) or not raw[field].strip():
                raise VoiceCatalogError(f"{source}: {field} gerekli")
        gender = raw.get("gender")
        if gender is not None and gender not in VOICE_GENDERS:
            raise VoiceCatalogError(f"{source}: gender {VOICE_GENDERS} içinden olmalı")
        sample = raw.get("sample")
        if sample is not None:
            if not isinstance(sample, str) or not _SAMPLE.fullmatch(sample):
                raise VoiceCatalogError(f"{source}: sample samples/<ad>.wav olmalı")
            if not _ENGINE.fullmatch(raw["engine_voice"]) or raw["engine_voice"].startswith("hv"):
                raise VoiceCatalogError(f"{source}: örnekli sesin engine_voice'u küçük harf/rakam, 'hv' ile "
                                        "başlamaz (kurum seslerinin öneki)")
        voice = Voice(sid, raw["name"].strip(), str(raw.get("description") or "").strip(),
                      tuple(VoiceTag(t) for t in tags), raw["language"],
                      gender=None if gender is None else VoiceGender(gender))
        out[sid] = CatalogVoice(voice, raw["family"], raw["engine_voice"], sample)
    return list(out.values())


def for_family(voices: list[CatalogVoice], family: str) -> dict[str, CatalogVoice]:
    """TTS modelinin ailesindeki sesler; varsayılan ses yoksa katalog eksiktir."""
    found = {v.voice.id: v for v in voices if v.family == family}
    if DEFAULT_VOICE not in found:
        raise VoiceCatalogError(f"'{family}' ailesi için '{DEFAULT_VOICE}' sesi katalogda yok (catalog/voices)")
    # Listede önce varsayılan ses, sonra ada göre
    order = sorted(found, key=lambda i: (i != DEFAULT_VOICE, found[i].voice.name.casefold()))
    return {i: found[i] for i in order}
