"""Markdown ön bilgisi (`---` arası YAML) + gövde: skill dosyaları (studio) ve paket dosyaları (marketplace) ortak."""
from __future__ import annotations

import re

import yaml

_FRONT = re.compile(r"\A---\s*\n(.*?)\n---\s*\n?", re.DOTALL)


def split_front_matter(text: str, what: str = "belge") -> tuple[dict, str]:
    """Ön bilgi yoksa, bozuksa ya da eşleme değilse ValueError."""
    match = _FRONT.match(text.replace("\r\n", "\n"))
    if not match:
        raise ValueError(f"{what}: '---' ön bilgisi gerekli")
    try:
        front = yaml.safe_load(match.group(1)) or {}
    except yaml.YAMLError as exc:
        raise ValueError(f"{what}: ön bilgi okunamadı ({exc.__class__.__name__})") from None
    if not isinstance(front, dict):
        raise ValueError(f"{what}: ön bilgi bir eşleme olmalı")
    return front, text[match.end():].strip()
