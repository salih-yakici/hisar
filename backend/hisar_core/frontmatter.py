"""Markdown ön bilgisi (`---` arası YAML) + gövde: skill dosyaları (studio) ve paket dosyaları (marketplace) ortak."""
from __future__ import annotations

import re
from typing import Any

import yaml

_FRONT = re.compile(r"\A---\s*\n(.*?)\n---\s*\n?", re.DOTALL)


def split_front_matter(text: str, what: str = "belge") -> tuple[dict[str, Any], str]:
    """Ön bilgi yoksa, bozuksa ya da eşleme değilse ValueError."""
    match = _FRONT.match(text.replace("\r\n", "\n"))
    if not match:
        raise ValueError(f"{what}: '---' ön bilgisi gerekli")
    try:
        loaded: Any = yaml.safe_load(match.group(1))
    except yaml.YAMLError as exc:
        raise ValueError(f"{what}: ön bilgi okunamadı ({exc.__class__.__name__})") from None
    front: dict[str, Any] = {} if loaded is None else loaded
    if not isinstance(loaded, dict | None):
        raise ValueError(f"{what}: ön bilgi bir eşleme olmalı")
    return front, text[match.end():].strip()
