"""Cevabın araç adımlarının konuşmada saklanan biçimi (KAY): izin listesinden geçmiş, jsonb'ye yazılabilir, sınırlı."""
from __future__ import annotations

import json
import math
import re
from collections.abc import Iterator, Sequence
from typing import Any

from hisar_core.json_values import is_array, is_object
from modules.conversations.contract import ChatStep, retained

# jsonb NUL'u, UTF-8 eşi olmayan vekil karakteri kabul etmez; araç çıktısı ve web içeriği dışarıdan gelir (K1)
_UNSTORABLE = re.compile("[\x00\ud800-\udfff]")
_FIELDS = ("error", "pending", "message", "count", "empty", "dry_run", "output", "duration_ms", "catalog", "title")
_DROP_ORDER = (("output", "message", "found_titles"), ("arguments",))       # sığmazsa önce sonuçlar, sonra girdiler


def steps_to_store(steps: Sequence[ChatStep], max_chars: int) -> list[dict[str, Any]] | None:
    """`max_chars` 0: saklama kapalı. Aşan kayıtta en uzun sonuçtan başlanarak düşülür; adım adları her zaman kalır."""
    if not steps or max_chars <= 0:
        return None
    out: list[dict[str, Any]] = [_clean(_row(retained(s))) for s in steps]
    size = _size(out)
    for keys in _DROP_ORDER:
        parts = [(_size(row[key]), row, key) for row in _flat(out) for key in keys if row.get(key)]
        for length, row, key in sorted(parts, key=lambda p: p[0], reverse=True):
            if size <= max_chars:
                return out
            row[key] = {} if key == "arguments" else None
            size -= length
    return out


def _row(step: ChatStep) -> dict[str, Any]:
    """`ChatStepOut` biçimi; boş alan yazılmaz. `link` yok: hesap bağlama düğmesi yalnızca canlı cevapta."""
    return {"tool": step.tool, "arguments": step.arguments, "ok": step.ok,
            **{f: value for f in _FIELDS if (value := getattr(step, f)) is not None and value is not False},
            **({"found_titles": list(step.found_titles)} if step.found_titles else {}),
            **({"steps": [_row(c) for c in step.children]} if step.children else {})}


def _flat(rows: list[dict[str, Any]]) -> Iterator[dict[str, Any]]:
    for row in rows:
        yield row
        yield from _flat(row.get("steps") or [])


def _size(value: Any) -> int:
    return len(json.dumps(value, ensure_ascii=False))


def _clean(value: Any) -> Any:
    if isinstance(value, str):
        return _UNSTORABLE.sub("", value)
    if is_object(value):
        return {_clean(k): _clean(v) for k, v in value.items()}
    if is_array(value):
        return [_clean(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return json.dumps(value)                      # "NaN", "Infinity", "-Infinity": jsonb sayı olarak reddeder
    return value
