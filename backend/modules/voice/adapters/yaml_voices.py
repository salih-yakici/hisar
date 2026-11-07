"""Ses kataloğunun dosya uygulaması: `catalog/voices/*.yaml` (salt okunur bağlanır; değişiklik yeniden başlatmayla)."""
from __future__ import annotations

from pathlib import Path

import yaml

from modules.voice.domain.voices import CatalogVoice, parse_voices


def load_voices(directory: Path) -> list[CatalogVoice]:
    files = sorted(directory.glob("*.yaml"))
    return parse_voices([(f.name, yaml.safe_load(f.read_text(encoding="utf-8")) or {}) for f in files])
