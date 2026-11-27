"""Görüşme sonucu (ADR-100, GS): modelin ham değerlerinden kayda geçecek belge — saf.

Her değer studio sözleşmesinin `validate_value`'ıyla denetlenir (kural kodda); metin değerleri kurumun koruma
kurallarıyla maskelenir; kayıt koşulu tutmazsa belge oluşmaz. Durum `ok` olmayan alanın değeri ve turu boş.
"""
from __future__ import annotations

import base64
import binascii
import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from hisar_core.errors import AppError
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


class OutcomeAbsence(StrEnum):
    """Sonuç yoksa neden (dışarı yalnızca bekliyor / yok ayrımı verilir)."""
    PENDING = "pending"          # görüşme anında şema açıktı, analiz sürüyor
    ABSENT = "absent"            # yok, başka kurum, şemasız, koşul tutmadı, analiz başarısız, süresi doldu


@dataclass(frozen=True)
class StoredOutcome:
    """Saklı görüşme sonucu (göç 0114): dış okuma (`/v1/audio/calls/...`) bunu döner."""
    call_id: UUID
    assistant: str
    assistant_version: int | None
    schema_name: str
    created_at: datetime
    values: dict[str, Any]
    statuses: dict[str, dict[str, str]]
    turns: dict[str, int | None]

    def fields(self) -> dict[str, dict[str, Any]]:
        """Alan → {value, status, turn, reason}: şekil sabit (reason her zaman, `invalid` dışında None; durum `ok`
        değilse değer ve tur None) — dış sözleşme (docs/03 › Görüşme sonucu)."""
        out: dict[str, dict[str, Any]] = {}
        for key, state in self.statuses.items():
            status = OutcomeStatus(state["status"])      # yazma yolu her alana koyar; bozuk saklı veri hata verir
            ok = status == OutcomeStatus.OK
            out[key] = {"value": self.values.get(key) if ok else None, "status": status,
                        "turn": self.turns.get(key) if ok else None,
                        "reason": state.get("reason") if status == OutcomeStatus.INVALID else None}
        return out


Position = tuple[datetime, UUID]          # sayfalama konumu: (created_at, call_id), eskiden yeniye


def encode_cursor(position: Position) -> str:
    """Opak imleç: yalnızca konum (mikrosaniye hassas zaman, görüşme kimliği), base64url."""
    raw = json.dumps([position[0].isoformat(), str(position[1])]).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode_cursor(cursor: str) -> Position:
    """Bozuk imleç `validation_error` (422)."""
    try:
        at, call_id = json.loads(base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)))
        when = datetime.fromisoformat(at)
        if when.tzinfo is None:
            raise ValueError("saat dilimsiz")
        return when, UUID(call_id)
    except (ValueError, TypeError, binascii.Error):
        raise AppError("validation_error", 422, "İmleç geçersiz; ilk sayfadan yeniden başla",
                       [{"field": "cursor", "issue": "invalid"}]) from None
