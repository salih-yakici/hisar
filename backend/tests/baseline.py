"""Taban listeleri (ANAYASA §15, ADR-094): `tests/baselines/<ad>.json` ile tam eşitlik.

Biçim `{"dosya": {"öğe": sayı}}`, anahtarlar sıralı; öğe kapsayan tanımın adı + değer (satır numarasından bağımsız).
Yeni ihlal de, giderilmiş ama tabandan silinmemiş ihlal de kırmızıdır (cırcır); taban yalnızca küçülür.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

BASELINES = Path(__file__).resolve().parent / "baselines"

Found = Counter[tuple[str, str]]


def tree(found: Found) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for (path, item), count in sorted(found.items()):
        out.setdefault(path, {})[item] = count
    return out


def dumps(found: Found) -> str:
    return json.dumps(tree(found), ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def load(name: str, directory: Path = BASELINES) -> Found:
    data = json.loads((directory / f"{name}.json").read_text(encoding="utf-8"))
    return Counter({(path, item): count for path, items in data.items() for item, count in items.items()})


def diff(expected: Found, found: Found) -> tuple[list[str], list[str]]:
    """(yeni, eskimiş): tabanda olmayan fazlalık ve tabanda olup artık bulunmayan."""
    new = [f"{p} :: {i} (+{n})" for (p, i), n in sorted((found - expected).items())]
    stale = [f"{p} :: {i} (-{n})" for (p, i), n in sorted((expected - found).items())]
    return new, stale


def assert_baseline(name: str, found: Found, directory: Path = BASELINES) -> None:
    new, stale = diff(load(name, directory), found)
    assert not new, f"Yeni ihlal ({name}; taban listesine eklenmez, düzelt — ANAYASA §15): {new}"
    assert not stale, f"Giderilmiş ihlal tabandan silinmeli ({directory.name}/{name}.json, cırcır): {stale}"
