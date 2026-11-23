"""KVKK paketi dosyadan (catalog/guardrails/*.yaml): açılışta doğrulanır, hatalı paket servisi başlatmaz."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

from modules.platform.contract import ACTIONS, CHECKS, Entity, Pack


def load_pack(path: Path) -> Pack:
    raw: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8"))
    entities: list[Entity] = []
    for e in raw["entities"]:
        re.compile(e["pattern"], re.IGNORECASE)            # derlenmeyen desen açılışta patlasın
        if e["default_action"] not in ACTIONS or not re.fullmatch(r"[A-Z0-9_]{2,24}", e["label"]):
            raise ValueError(f"guardrail paketi: geçersiz desen {e.get('slug')}")
        if e.get("checksum") not in (None, *CHECKS):
            raise ValueError(f"guardrail paketi: bilinmeyen sağlama {e.get('checksum')}")
        examples: dict[str, Any] = e.get("examples") or {}
        entities.append(Entity(e["slug"], e["name"], e["label"], " ".join(str(e["description"]).split()),
                               e["pattern"], bool(e["default_enabled"]), e["default_action"],
                               tuple(examples.get("match") or ()), tuple(examples.get("no_match") or ()),
                               e.get("checksum")))
    slugs = [e.slug for e in entities]
    if len(slugs) != len(set(slugs)):
        raise ValueError("guardrail paketi: aynı slug iki kez")
    return Pack(int(raw["version"]), raw["name"], " ".join(str(raw["description"]).split()), tuple(entities))
