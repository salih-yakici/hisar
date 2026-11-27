"""Görüşme sonucu şeması (ADR-100, GS): asistanın kaydedeceği alanlar — tanım, kural doğrulaması ve değer doğrulaması.

Kanaldan bağımsız ve saf: şema asistan tanımının kökünde (`Definition.outcome`) sürümlenir; değer doğrulaması
(`validate_value`) görüşme sonrası çıkarmada tek yer. Alan türleri platformun, alanlar kurumun. Tür başına kural ve
değer doğrulayıcısı kayıt defterinde (`_TYPES`); yeni tür yeni kayıt, `if/elif` yok.
"""
from __future__ import annotations

import math
import re
import unicodedata
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime, time
from enum import StrEnum
from typing import Any
from zoneinfo import ZoneInfo

from hisar_core.errors import AppError
from hisar_core.json_values import is_array, is_object

FIELDS_MAX = 20
KEY = re.compile(r"[a-z][a-z0-9_]{0,39}")
NAME = re.compile(r"[a-z0-9][a-z0-9-]{1,48}[a-z0-9]")
DESCRIPTION_MAX = 200
TEXT_MAX = 500
CHOICES_MIN, CHOICES_MAX, CHOICE_MAX = 2, 20, 40
DAYS_LIMIT = 366                       # tarih aralığı görüşme gününden ± bu kadar gün
NUMBER_LIMIT = 10**12
CURRENCY = re.compile(r"[A-Z]{3}")     # ISO 4217
HOUR = re.compile(r"([01]\d|2[0-3]):[0-5]\d")
HOURS_PAIR = 2                         # mesai saatleri: [başlangıç, bitiş]
ISO_DATE_LEN = 10                      # YYYY-AA-GG


class FieldType(StrEnum):
    INTEGER = "integer"
    CHOICE = "choice"
    BOOLEAN = "boolean"
    TEXT = "text"
    DATE = "date"
    DATETIME = "datetime"
    MONEY = "money"


class OutcomeStatus(StrEnum):
    OK = "ok"                      # türe ve kurala uyuyor
    UNANSWERED = "unanswered"      # konuşmada geçmedi
    INVALID = "invalid"            # model değer yazdı ama kural dışı; değer kayda geçmez


def _fail(message: str) -> AppError:
    return AppError("validation_error", 422, f"Görüşme sonucu: {message}")


# --- Kural doğrulayıcıları (tanım kaydedilirken) -------------------------------------------------------------
def _number(rule: Mapping[str, Any], key: str, default: float | None = None) -> float | None:
    value = rule.get(key, default)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int | float) or abs(value) > NUMBER_LIMIT:
        raise _fail(f"'{key}' sayı olmalı")
    return value


def _range_rule(rule: Mapping[str, Any], *, integer: bool) -> dict[str, Any]:
    low, high = _number(rule, "min"), _number(rule, "max")
    if integer and any(v is not None and v != int(v) for v in (low, high)):
        raise _fail("tam sayı alanında sınırlar tam sayı olmalı")
    if low is not None and high is not None and low > high:
        raise _fail("en küçük değer en büyükten büyük olamaz")
    return {k: (int(v) if integer else v) for k, v in (("min", low), ("max", high)) if v is not None}


def _integer_rule(rule: Mapping[str, Any]) -> dict[str, Any]:
    return _range_rule(rule, integer=True)


def _choice_rule(rule: Mapping[str, Any]) -> dict[str, Any]:
    raw = rule.get("values")
    if not is_array(raw):
        raise _fail("seçim alanında değer listesi gerekli")
    values = list(dict.fromkeys(" ".join(unicodedata.normalize("NFC", str(v)).split()) for v in raw))
    values = [v for v in values if v]
    if not CHOICES_MIN <= len(values) <= CHOICES_MAX or any(len(v) > CHOICE_MAX for v in values):
        raise _fail(f"seçim alanında {CHOICES_MIN}–{CHOICES_MAX} değer, değer en çok {CHOICE_MAX} karakter")
    return {"values": values}


def _no_rule(_rule: Mapping[str, Any]) -> dict[str, Any]:
    return {}


def _text_rule(rule: Mapping[str, Any]) -> dict[str, Any]:
    limit = rule.get("max_length", TEXT_MAX)
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= TEXT_MAX:
        raise _fail(f"metin uzunluğu 1–{TEXT_MAX}")
    return {"max_length": limit}


def _days(rule: Mapping[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key in ("min_days", "max_days"):
        value = rule.get(key)
        if value is None:
            continue
        if isinstance(value, bool) or not isinstance(value, int) or abs(value) > DAYS_LIMIT:
            raise _fail(f"'{key}' görüşme gününe göre ±{DAYS_LIMIT} gün")
        out[key] = value
    if "min_days" in out and "max_days" in out and out["min_days"] > out["max_days"]:
        raise _fail("tarih aralığında başlangıç bitişten sonra olamaz")
    return out


def _datetime_rule(rule: Mapping[str, Any]) -> dict[str, Any]:
    out = _days(rule)
    hours = rule.get("business_hours")
    if hours is not None:
        pair = [h for h in hours if isinstance(h, str) and HOUR.fullmatch(h)] if is_array(hours) else []
        if len(pair) != HOURS_PAIR or pair[0] >= pair[1]:
            raise _fail("mesai saatleri [\"SS:DD\", \"SS:DD\"] biçiminde, başlangıç bitişten önce")
        out["business_hours"] = pair
    return out


def _money_rule(rule: Mapping[str, Any]) -> dict[str, Any]:
    currency = str(rule.get("currency") or "TRY")
    if not CURRENCY.fullmatch(currency):
        raise _fail("para birimi üç büyük harf (ISO 4217)")
    return {"currency": currency, **_range_rule(rule, integer=False)}


# --- Değer doğrulayıcıları (görüşme sonrası, kanaldan bağımsız) ---------------------------------------------
@dataclass(frozen=True)
class ValueContext:
    """Göreli kuralların dayanağı: görüşmenin günü ve kurumun saat dilimi (kurum ayarından; sabit yazılmaz)."""
    call_date: date
    timezone: str


Checked = tuple[Any, str | None]      # (değer, ret nedeni)


def _bounds(rule: Mapping[str, Any], low: str, high: str) -> str:
    """Kuralın tanımlı sınırları ("en az …, en çok …"); yalnızca tanımlı olan yazılır."""
    parts = [f"en az {rule[low]}"] if low in rule else []
    return ", ".join(parts + ([f"en çok {rule[high]}"] if high in rule else []))


def _in_range(value: float, rule: Mapping[str, Any]) -> str | None:
    """Neden reddedilen değeri taşımaz, yalnızca kuralı söyler (ADR-100 md. 3; GS sürüm 7, security şart 2)."""
    if "min" in rule and value < rule["min"] or "max" in rule and value > rule["max"]:
        return f"aralık dışı ({_bounds(rule, 'min', 'max')})"
    return None


def _integer_value(raw: Any, rule: Mapping[str, Any], _ctx: ValueContext) -> Checked:
    if isinstance(raw, bool) or not isinstance(raw, int | float) or not math.isfinite(raw) or raw != int(raw):
        return None, "tam sayı değil"
    return int(raw), _in_range(int(raw), rule)


def _choice_value(raw: Any, rule: Mapping[str, Any], _ctx: ValueContext) -> Checked:
    return raw, None if isinstance(raw, str) and raw in rule["values"] else "listede yok"


def _boolean_value(raw: Any, _rule: Mapping[str, Any], _ctx: ValueContext) -> Checked:
    return raw, None if isinstance(raw, bool) else "evet / hayır değil"


def _text_value(raw: Any, rule: Mapping[str, Any], _ctx: ValueContext) -> Checked:
    if not isinstance(raw, str):
        return None, "metin değil"
    text = " ".join(unicodedata.normalize("NFC", raw).split())
    if not text:
        return None, "boş"
    return text, None if len(text) <= rule["max_length"] else f"uzunluk {len(text)} > {rule['max_length']}"


def _day_offset(day: date, rule: Mapping[str, Any], ctx: ValueContext) -> str | None:
    offset = (day - ctx.call_date).days
    if "min_days" in rule and offset < rule["min_days"] or "max_days" in rule and offset > rule["max_days"]:
        return "tarih izin verilen aralığın dışında"
    return None


def _date_value(raw: Any, rule: Mapping[str, Any], ctx: ValueContext) -> Checked:
    try:
        day = date.fromisoformat(raw) if isinstance(raw, str) and len(raw) == ISO_DATE_LEN else None
    except ValueError:
        day = None
    if day is None:
        return None, "tarih biçimi YYYY-AA-GG değil"
    return day.isoformat(), _day_offset(day, rule, ctx)


def _datetime_value(raw: Any, rule: Mapping[str, Any], ctx: ValueContext) -> Checked:
    try:
        moment = datetime.fromisoformat(raw) if isinstance(raw, str) else None
    except ValueError:
        moment = None
    if moment is None:
        return None, "tarih-saat biçimi ISO 8601 değil"
    zone = ZoneInfo(ctx.timezone)
    local = moment.replace(tzinfo=zone) if moment.tzinfo is None else moment.astimezone(zone)
    reason = _day_offset(local.date(), rule, ctx)
    hours = rule.get("business_hours")
    if reason is None and hours and not time.fromisoformat(hours[0]) <= local.time() <= time.fromisoformat(hours[1]):
        reason = f"mesai saatleri dışında ({hours[0]}–{hours[1]})"
    return local.isoformat(), reason


def _money_value(raw: Any, rule: Mapping[str, Any], _ctx: ValueContext) -> Checked:
    if isinstance(raw, bool) or not isinstance(raw, int | float) or not math.isfinite(raw) or abs(raw) > NUMBER_LIMIT:
        return None, "tutar değil"
    return raw, _in_range(raw, rule)


@dataclass(frozen=True)
class _TypeSpec:
    rule: Callable[[Mapping[str, Any]], dict[str, Any]]
    value: Callable[[Any, Mapping[str, Any], ValueContext], Checked]
    json_type: str                                     # modele giden değer tipi (null ile birlikte)


_TYPES: dict[FieldType, _TypeSpec] = {
    FieldType.INTEGER: _TypeSpec(_integer_rule, _integer_value, "integer"),
    FieldType.CHOICE: _TypeSpec(_choice_rule, _choice_value, "string"),
    FieldType.BOOLEAN: _TypeSpec(_no_rule, _boolean_value, "boolean"),
    FieldType.TEXT: _TypeSpec(_text_rule, _text_value, "string"),
    FieldType.DATE: _TypeSpec(_days, _date_value, "string"),
    FieldType.DATETIME: _TypeSpec(_datetime_rule, _datetime_value, "string"),
    FieldType.MONEY: _TypeSpec(_money_rule, _money_value, "number"),
}
_TYPE_VALUES = frozenset(t.value for t in FieldType)


# --- Tanım ---------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class OutcomeField:
    key: str
    type: FieldType
    description: str = ""
    rule: Mapping[str, Any] = field(default_factory=dict[str, Any])

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {"key": self.key, "type": str(self.type), "description": self.description}
        if self.rule:
            d["rule"] = dict(self.rule)
        return d

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> OutcomeField:
        kind = str(d.get("type") or "")
        return cls(key=str(d.get("key") or ""), type=FieldType(kind) if kind in _TYPE_VALUES else FieldType.TEXT,
                   description=str(d.get("description") or ""),
                   rule=dict(d["rule"]) if is_object(d.get("rule")) else {})

    def validated(self) -> OutcomeField:
        key = self.key.strip()
        if not KEY.fullmatch(key):
            raise _fail(f"alan adı küçük harf, rakam ve alt çizgi (en çok 40, harfle başlar): {key[:40]!r}")
        if str(self.type) not in _TYPE_VALUES:
            raise _fail(f"alan türü: {', '.join(sorted(_TYPE_VALUES))}")
        description = " ".join(unicodedata.normalize("NFC", self.description).split())
        if len(description) > DESCRIPTION_MAX:
            raise _fail(f"açıklama en çok {DESCRIPTION_MAX} karakter")
        kind = FieldType(str(self.type))
        return OutcomeField(key, kind, description, _TYPES[kind].rule(self.rule))


@dataclass(frozen=True)
class RecordWhen:
    """Kayıt koşulu (K2): yalnızca bu alan bu değeri aldıysa sonuç yazılır."""
    field: str
    equals: str | int | bool

    def to_dict(self) -> dict[str, Any]:
        return {"field": self.field, "equals": self.equals}


@dataclass(frozen=True)
class OutcomeSchema:
    """Asistanın görüşme sonucu şeması. Varsayılan kapalı: kapalıyken hiçbir görüşmede sonuç çıkarılmaz (ADR-100)."""
    enabled: bool = False
    name: str = ""
    fields: tuple[OutcomeField, ...] = ()
    record_when: RecordWhen | None = None

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {"enabled": self.enabled, "name": self.name, "fields": [f.to_dict() for f in self.fields]}
        if self.record_when is not None:
            d["record_when"] = self.record_when.to_dict()
        return d

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> OutcomeSchema:
        when = d.get("record_when")
        raw_fields = d.get("fields")
        equals = when.get("equals") if is_object(when) else None
        return cls(enabled=bool(d.get("enabled", False)), name=str(d.get("name") or ""),
                   fields=tuple(OutcomeField.from_dict(f) for f in (raw_fields if is_array(raw_fields) else ())
                                if is_object(f)),
                   record_when=RecordWhen(str(when.get("field") or ""),
                                          equals if isinstance(equals, str | int | bool) else str(equals))
                   if is_object(when) else None)

    def validated(self) -> OutcomeSchema:
        """Ad (kısa ad biçimi), 1–20 alan, alan adı tekil, kayıt koşulu var olan alana ve onun türüne uygun değere."""
        if not self.enabled and not self.fields:
            return OutcomeSchema()
        name = self.name.strip()
        if not NAME.fullmatch(name):
            raise _fail("şema adı küçük harf, rakam ve tire (3–50)")
        fields = tuple(f.validated() for f in self.fields)
        if not 1 <= len(fields) <= FIELDS_MAX:
            raise _fail(f"1–{FIELDS_MAX} alan")
        keys = [f.key for f in fields]
        if len(set(keys)) != len(keys):
            raise _fail("alan adları tekil olmalı")
        return OutcomeSchema(bool(self.enabled), name, fields, self._when(fields))

    def _when(self, fields: tuple[OutcomeField, ...]) -> RecordWhen | None:
        if self.record_when is None:
            return None
        target = next((f for f in fields if f.key == self.record_when.field), None)
        if target is None:
            raise _fail(f"kayıt koşulu var olmayan alana bağlı: {self.record_when.field[:40]!r}")
        if target.type not in (FieldType.CHOICE, FieldType.BOOLEAN, FieldType.INTEGER):
            raise _fail("kayıt koşulu yalnızca seçim, evet/hayır ya da tam sayı alanına bağlanır")
        # Koşul alanı seçim / evet-hayır / tam sayı: değer doğrulayıcıları tarih ve saat dilimi kullanmaz
        value, reason = _TYPES[target.type].value(self.record_when.equals, target.rule, ValueContext(date.min, ""))
        if reason is not None:
            raise _fail(f"kayıt koşulunun değeri alana uymuyor ({reason})")
        return RecordWhen(target.key, value)

    def should_record(self, values: Mapping[str, Any]) -> bool:
        return self.record_when is None or values.get(self.record_when.field) == self.record_when.equals


# --- Görüşme sonrası ---------------------------------------------------------------------------------------
@dataclass(frozen=True)
class OutcomeValue:
    value: Any
    status: OutcomeStatus
    reason: str | None = None


def validate_value(f: OutcomeField, raw: Any, ctx: ValueContext) -> OutcomeValue:
    """Modelin yazdığı değer → kayda geçecek değer ve durum. Söylenmeyen (null) `unanswered`; kural dışı `invalid`
    (değer None, neden yazılı). Kural koddadır: modele güvenilmez (ADR-100 madde 3)."""
    if raw is None:
        return OutcomeValue(None, OutcomeStatus.UNANSWERED)
    value, reason = _TYPES[f.type].value(raw, f.rule, ctx)
    if reason is not None:
        return OutcomeValue(None, OutcomeStatus.INVALID, reason)
    return OutcomeValue(value, OutcomeStatus.OK)


def value_schema(f: OutcomeField) -> dict[str, Any]:
    """Modele giden değer şeması (katı JSON şeması, null olabilir). Seçim alanında değer listesi `enum`; aralık ve
    uzunluk burada değil, `validate_value`'da."""
    spec: dict[str, Any] = {"type": [_TYPES[f.type].json_type, "null"]}
    if f.type == FieldType.CHOICE:
        spec["enum"] = [*f.rule["values"], None]
    return spec
