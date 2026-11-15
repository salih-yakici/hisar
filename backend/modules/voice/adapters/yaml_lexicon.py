"""Merkezi sözlüğün dosya uygulaması (ADR-088 ek): `catalog/voices/lexicon/*.yaml` (ses kataloğuyla aynı salt okunur
bağlama; değişiklik dağıtım ve yeniden başlatmayla). Klasör yoksa merkezi sözlük boş (yerel, test); dosya bozuksa
süreç açılmaz."""
from __future__ import annotations

from pathlib import Path

import yaml

from modules.voice.domain.lexicon import CentralTerm, parse_central


def load_central(directory: Path) -> list[CentralTerm]:
    files = sorted(directory.glob("*.yaml")) if directory.is_dir() else []
    return parse_central([(f.name, yaml.safe_load(f.read_text(encoding="utf-8"))) for f in files])
