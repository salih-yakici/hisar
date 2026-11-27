"""Görüşme sonucu (ADR-100, GS): modelin ham değerlerinden kayda geçecek belge — saf.

Her değer studio sözleşmesinin `validate_value`'ıyla denetlenir (kural kodda); metin değerleri kurumun koruma
kurallarıyla maskelenir; kayıt koşulu tutmazsa belge oluşmaz. Durum `ok` olmayan alanın değeri ve turu boş.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from modules.studio.contract import FieldType, OutcomeSchema, OutcomeStatus, ValueContext, validate_value

Mask = Callable[[str, int], str]          # (metin, uzunluk sınırı) → maskeli metin


@dataclass(frozen=True)
class CallOutcome:
    schema_name: str
    values: dict[str, Any]
    statuses: dict[str, dict[str, str]]      # alan → {"status": ok | unanswered | invalid, "reason"?}
    turns: dict[str, int | None]


def build_outcome(schema: OutcomeSchema, raw: dict[str, tuple[Any, int | None]], ctx: ValueContext,
                  mask: Mask) -> CallOutcome | None:
    values: dict[str, Any] = {}
    statuses: dict[str, dict[str, str]] = {}
    turns: dict[str, int | None] = {}
    for f in schema.fields:
        given, turn = raw.get(f.key, (None, None))
        checked = validate_value(f, given, ctx)
        value = checked.value
        if checked.status == OutcomeStatus.OK and f.type == FieldType.TEXT and isinstance(value, str):
            value = mask(value, int(f.rule["max_length"]))
        values[f.key] = value
        statuses[f.key] = {"status": str(checked.status), **({"reason": checked.reason} if checked.reason else {})}
        turns[f.key] = turn if checked.status == OutcomeStatus.OK else None
    if not schema.should_record(values):
        return None
    return CallOutcome(schema.name, values, statuses, turns)
