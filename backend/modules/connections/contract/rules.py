"""Kurum araç kuralları (ADR-049): biçim ve değerlendirme — saf; harness çalışma anında, connections doğrulamada.
Argüman örüntüleri evaluation sözleşmesinde (ADR-047)."""
from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from hisar_core.json_values import is_array, is_object
from modules.evaluation.contract import pattern_matches, pattern_text  # argüman örüntüleri evaluation'da (ADR-047)

# Kural = araç (ya da bağlantının bütün araçları) + koşullar (hepsi sağlanmalı) + sonuç. Sıraya göre ilk eşleşen karar
# verir: `allow` istisnadır, `approve` onay ister (yalnızca yazma aracında), `deny` engeller. Kurallar izin katmanının
# kararını yalnızca daraltır — tek istisna `auto` (ADR-049 eki, ADR-075): otonom görevde (kanal `task`, kademe 3,
# kapıyı geçmiş görev) eşleşen yazma onaysız çalışır. `auto` her zaman `deny` / `approve`'dan sonra değerlendirilir.
# `second` (dört göz, KK-B): isteyenin onayından sonra başka bir yönetici (ya da kuralda seçilenler) onaylar; yalnızca
# yazma aracında. İkinci onay yalnızca portal sohbetinde ve görevde yürür; önizleme / değerlendirmede `approve` (kuru
# çalışır), API ve gömmede `deny` (ikinci kişiye sorulamayan kanalda işlem yapılmaz).

OPS = ("eq", "neq", "contains", "not_contains", "starts_with", "in", "not_in", "lte", "gte", "exists", "missing",
       "matches")
EFFECTS = ("allow", "approve", "deny", "auto", "second")
SECOND_CHANNELS = ("portal", "task")     # ikinci onayın yürüdüğü kanallar
APPROVERS_MAX = 20
AUTO_CHANNELS = ("task",)          # `auto` yalnızca otonom görevde
CHANNELS = ("portal", "api", "embed", "preview", "eval", "task", "voice")
ALL_TOOLS = "*"
CONDITIONS_MAX = 10
RULE_NAME_MAX, MESSAGE_MAX, FIELD_MAX, VALUE_MAX, LIST_MAX = 80, 300, 120, 200, 50
_MISSING = object()


@dataclass(frozen=True)
class Condition:
    field: str                 # iç içe yol: fields.project.key
    op: str
    value: str | list[str] | None = None


@dataclass(frozen=True)
class ToolRule:
    id: UUID | None
    name: str
    connection: str            # bağlantı kısa adı
    tool: str                  # araç adı ya da "*"
    conditions: tuple[Condition, ...]
    effect: str
    message: str = ""
    assistants: tuple[str, ...] = ()     # asistan kısa adları; boş = hepsi
    channels: tuple[str, ...] = ()       # boş = hepsi
    enabled: bool = True
    position: int = 0
    approvers: tuple[str, ...] = ()      # `second`: onaylayabilecek yöneticiler (kullanıcı kimliği); boş = hepsi


@dataclass(frozen=True)
class Verdict:
    rule: ToolRule | None
    effect: str | None         # None: hiçbir kural eşleşmedi
    warnings: tuple[str, ...] = field(default_factory=tuple)


def _norm(value: object) -> str:
    text = value if isinstance(value, str) else pattern_text(value)
    return " ".join(unicodedata.normalize("NFC", text).replace("İ", "i").replace("I", "ı").lower().split())


def _number(value: object) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        return float(value)
    try:
        return float(str(value).replace(",", "."))
    except ValueError:
        return None


def _lookup(arguments: dict[str, Any], path: str) -> object:
    current: object = arguments
    for part in path.split("."):
        if is_object(current) and part in current:
            current = current[part]
        elif is_array(current) and part.isdigit() and int(part) < len(current):
            current = current[int(part)]
        else:
            return _MISSING
    return current


def condition_holds(c: Condition, arguments: dict[str, Any]) -> bool:
    value = _lookup(arguments, c.field)
    if c.op == "exists":
        return value is not _MISSING and value not in (None, "", [], {})
    if c.op == "missing":
        return value is _MISSING or value in (None, "", [], {})
    if value is _MISSING:
        return c.op in ("neq", "not_contains", "not_in")          # olmayan alan "eşit değil"
    return _compare(c, value)


def _compare(c: Condition, value: object) -> bool:
    """Var olan alanın değeri koşulun işleciyle."""
    match c.op:
        case "eq":
            return _norm(value) == _norm(c.value)
        case "neq":
            return _norm(value) != _norm(c.value)
        case "contains":
            return _norm(c.value) in _norm(value)
        case "not_contains":
            return _norm(c.value) not in _norm(value)
        case "starts_with":
            return _norm(value).startswith(_norm(c.value))
        case "in":
            return _norm(value) in {_norm(v) for v in c.value or ()}
        case "not_in":
            return _norm(value) not in {_norm(v) for v in c.value or ()}
        case "lte" | "gte":
            left, right = _number(value), _number(c.value)
            if left is None or right is None:
                return False
            return left <= right if c.op == "lte" else left >= right
        case "matches":
            return pattern_matches("re:" + str(c.value), value)
        case _:
            return False


def applies(rule: ToolRule, connection: str, tool: str, assistant: str, channel: str) -> bool:
    return (rule.enabled and rule.connection == connection and rule.tool in (ALL_TOOLS, tool)
            and (not rule.assistants or assistant in rule.assistants)
            and (not rule.channels or channel in rule.channels))


def _second_in(channel: str) -> str:
    if channel in SECOND_CHANNELS:
        return "second"
    return "approve" if channel in ("preview", "eval") else "deny"


def evaluate(rules: list[ToolRule] | tuple[ToolRule, ...], connection: str, tool: str, arguments: dict[str, Any],
             assistant: str, channel: str, *, write: bool) -> Verdict:
    """Sıraya göre ilk eşleşen kural. Okuma aracında `approve` / `second` (onay akışı yok) `deny` sayılmaz, atlanır;
    `second` kanala göre (`_second_in`). `auto`
    ikinci turda: daraltan bir kural (`deny` / `approve`) eşleştiyse o geçerlidir; yalnızca yazma aracında ve
    `task` kanalında."""
    ordered = sorted(rules, key=lambda r: r.position)
    first = Verdict(None, None)
    for rule in ordered:
        if rule.effect == "auto" or not applies(rule, connection, tool, assistant, channel):
            continue
        if rule.effect in ("approve", "second") and not write:
            continue
        if all(condition_holds(c, arguments) for c in rule.conditions):
            first = Verdict(rule, rule.effect if rule.effect != "second" else _second_in(channel))
            break
    if first.effect in ("deny", "approve", "second") or not write or channel not in AUTO_CHANNELS:
        return first
    for rule in ordered:
        if rule.effect == "auto" and applies(rule, connection, tool, assistant, channel) \
                and all(condition_holds(c, arguments) for c in rule.conditions):
            return Verdict(rule, "auto")
    return first


