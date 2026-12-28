"""Katalog dosyaları (salt okunur bağlı `catalog/`): harness talimatı (ADR-041)."""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from modules.harness.domain.prompt import HarnessPrompt, parse_harness


def load_harness(path: Path) -> HarnessPrompt:
    """Açılışta okunur; dosya yoksa ya da bozuksa servis başlamaz (kurallarsız ajan çalışmaz). Yanındaki
    `sealed.md` mühürlü ajanın ek kuralıdır (MP adım 5); o da zorunlu ve aynı biçimde."""
    sealed = parse_harness((path.parent / "sealed.md").read_text(encoding="utf-8"))
    return replace(parse_harness(path.read_text(encoding="utf-8")), sealed=sealed.text)
