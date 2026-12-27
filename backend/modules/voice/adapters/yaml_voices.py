"""Ses kataloğunun dosya uygulaması: `catalog/voices/*.yaml` (salt okunur bağlanır; değişiklik yeniden başlatmayla).
Örnekli hazır sesin kaydı `catalog/voices/samples/` altından açılışta okunur; dosya yoksa süreç açılmaz."""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import yaml

from modules.voice.domain.voices import CatalogVoice, PresetVoices, VoiceCatalogError, parse_voices, preset_voices


def load_voices(directory: Path) -> list[CatalogVoice]:
    files = sorted(directory.glob("*.yaml"))
    voices = parse_voices([(f.name, yaml.safe_load(f.read_text(encoding="utf-8")) or {}) for f in files])
    return [_with_sample(directory, v) for v in voices]


def load_presets(directory: Path, family: str | None, *, registry: bool) -> PresetVoices:
    """Hazır ses bilgisi (GSS Y9): bileşim süreç açılışında bir kez okur ve `PgVoiceTables`'a bağlar. `family`
    seslendirme rolünün ailesi (`engines.tts_family`), `registry` modelin kayıt defteri var mı. Katalog bozuksa
    (görüşme sesi yok / örneksiz, ikinci örneksiz hazır ses) süreç açılmaz."""
    return preset_voices(load_voices(directory), family, registry=registry)


def _with_sample(directory: Path, voice: CatalogVoice) -> CatalogVoice:
    if voice.sample is None:
        return voice
    path = directory / voice.sample
    if not path.is_file():
        raise VoiceCatalogError(f"{voice.voice.id}: örnek kayıt yok: {voice.sample}")
    return replace(voice, sample_audio=path.read_bytes())
