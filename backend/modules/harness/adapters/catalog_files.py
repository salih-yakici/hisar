"""Katalog dosyaları (salt okunur bağlı `catalog/`): harness talimatı ve bağlantı kartı ipuçları (ADR-041)."""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Any

import yaml

from modules.harness.domain.prompt import HarnessPrompt, parse_harness


def load_harness(path: Path) -> HarnessPrompt:
    """Açılışta okunur; dosya yoksa ya da bozuksa servis başlamaz (kurallarsız ajan çalışmaz). Yanındaki
    `sealed.md` mühürlü ajanın ek kuralıdır (MP adım 5); o da zorunlu ve aynı biçimde."""
    sealed = parse_harness((path.parent / "sealed.md").read_text(encoding="utf-8"))
    return replace(parse_harness(path.read_text(encoding="utf-8")), sealed=sealed.text)


def load_mcp_hints(path: Path) -> dict[str, dict[str, str]]:
    """Kart → {empty, error} ipucu (araç sonucu sözleşmesi). Dosya yoksa ipucu yok."""
    if not path.is_file():
        return {}
    raw: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    out: dict[str, dict[str, str]] = {}
    for card in raw.get("servers") or ():
        hints: dict[str, Any] = card.get("hints") or {}
        clean = {k: " ".join(str(v).split()) for k, v in hints.items() if k in ("empty", "error") and v}
        if clean:
            out[str(card["slug"])] = clean
    return out
