"""Katalog dosyaları (salt okunur bağlı `catalog/`): harness talimatı ve bağlantı kartı ipuçları (ADR-041)."""
from __future__ import annotations

from pathlib import Path

import yaml

from agent_service.domain.prompt import HarnessPrompt, parse_harness


def load_harness(path: Path) -> HarnessPrompt:
    """Açılışta okunur; dosya yoksa ya da bozuksa servis başlamaz (kurallarsız ajan çalışmaz)."""
    return parse_harness(path.read_text(encoding="utf-8"))


def load_mcp_hints(path: Path) -> dict[str, dict[str, str]]:
    """Kart → {empty, error} ipucu (araç sonucu sözleşmesi). Dosya yoksa ipucu yok."""
    if not path.is_file():
        return {}
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    out: dict[str, dict[str, str]] = {}
    for card in raw.get("servers") or []:
        hints = card.get("hints") or {}
        clean = {k: " ".join(str(v).split()) for k, v in hints.items() if k in ("empty", "error") and v}
        if clean:
            out[str(card["slug"])] = clean
    return out
