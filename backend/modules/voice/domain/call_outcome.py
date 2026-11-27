"""Görüşme sonucu (ADR-100, GS): modelin ham değerlerinden kayda geçecek belge — saf.

Her değer studio sözleşmesinin `validate_value`'ıyla denetlenir (kural kodda); metin değerleri kurumun koruma
kurallarıyla maskelenir; kayıt koşulu tutmazsa belge oluşmaz. Durum `ok` olmayan alanın değeri ve turu boş.
"""
from __future__ import annotations

import base64
import binascii
import json
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from hisar_core.errors import AppError
from modules.studio.contract import FieldType, OutcomeSchema, OutcomeStatus, ValueContext, validate_value
from modules.voice.contract import ExportedOutcome, OutcomePosition, StoredOutcome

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




def outcome_fields(stored: StoredOutcome) -> dict[str, dict[str, Any]]:
    """Alan → {value, status, turn, reason}: şekil sabit (reason her zaman, `invalid` dışında None; durum `ok` değilse
    değer ve tur None) — dış sözleşme (docs/03 › Görüşme sonucu), portal detayı ve CSV aynı şekli kullanır."""
    out: dict[str, dict[str, Any]] = {}
    for key, state in stored.statuses.items():
        status = OutcomeStatus(state["status"])      # yazma yolu her alana koyar; bozuk saklı veri hata verir
        ok = status == OutcomeStatus.OK
        out[key] = {"value": stored.values.get(key) if ok else None, "status": status,
                    "turn": stored.turns.get(key) if ok else None,
                    "reason": state.get("reason") if status == OutcomeStatus.INVALID else None}
    return out


def encode_cursor(position: OutcomePosition) -> str:
    """Opak imleç: yalnızca konum (mikrosaniye hassas zaman, görüşme kimliği), base64url."""
    raw = json.dumps([position[0].isoformat(), str(position[1])]).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode_cursor(cursor: str) -> OutcomePosition:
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


# --- CSV (GS adım 5a): ürünün tek CSV biçimi (`frontend/src/lib/csv.ts`, DZ3 B6) — `;`, CRLF, UTF-8 BOM ---
CSV_BOM, CSV_SEPARATOR, CSV_LINE_END = "\ufeff", ";", "\r\n"
_FORMULA_START = re.compile(r"^[=+\-@\t\r]")
_NEEDS_QUOTES = re.compile(r"[;\"\r\n]")
_STATUS_SUFFIX = "_durum"
CSV_FIXED = ("call_id", "tarih", "asistan_surumu")
CsvCell = str | int | float | bool | None


def csv_columns(schemas: list[OutcomeSchema]) -> list[str]:
    """Alan sütunları: en yeni sürümün (listenin başı) alan sırası, eskide olup yenide olmayanlar sona; tekrar yok."""
    keys: list[str] = []
    for schema in schemas:
        keys += [f.key for f in schema.fields if f.key not in keys]
    return keys


def csv_header(columns: list[str]) -> list[str]:
    return [*CSV_FIXED, *(c for key in columns for c in (key, key + _STATUS_SUFFIX))]


CSV_DATE = "%Y-%m-%d %H:%M"         # K18: kurumun saat diliminde, dakika hassasiyetinde (Excel tarih olarak tanır)


def csv_row(row: ExportedOutcome, columns: list[str], tz: ZoneInfo) -> list[CsvCell]:
    """Tipli hücreler: sabit sütunlar (tarih görüşmenin, kurumun diliminde), sonra her alan için değer ve durum (alan
    bu sürümde yoksa iki boş hücre)."""
    outcome = row.outcome
    fields = outcome_fields(outcome)
    cells: list[CsvCell] = [str(outcome.call_id), row.call_at.astimezone(tz).strftime(CSV_DATE),
                            outcome.assistant_version]
    for key in columns:
        f = fields.get(key)
        cells += [None, None] if f is None else [f["value"], str(f["status"])]
    return cells


def csv_cell(value: CsvCell) -> str:
    """Tek hücre kuralı: boş → boş; evet / hayır alanı `evet` / `hayir` (`bool` `int`'ten önce); sayı kaçışsız, ondalık
    virgül; metin `= + - @ \\t \\r` ile başlarsa `'` ön eki ve tırnak (OWASP CSV Injection); `;`, `"`, satır sonu
    içeren metin tırnaklı."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "evet" if value else "hayir"
    if isinstance(value, float) and value.is_integer():
        value = int(value)                           # `100.0` → `100` (csv.ts `String(100)` ile aynı)
    if isinstance(value, int | float):
        return str(value).replace(".", ",")
    formula = bool(_FORMULA_START.match(value))
    text = f"'{value}" if formula else value
    return '"' + text.replace('"', '""') + '"' if formula or _NEEDS_QUOTES.search(text) else text


def csv_line(cells: Sequence[CsvCell]) -> str:
    return CSV_SEPARATOR.join(csv_cell(c) for c in cells) + CSV_LINE_END
