"""Bağlı sistem araçları için kurum kuralları (ADR-049): biçim, doğrulama ve değerlendirme — saf, portal ve ajan ortak.

Kural = araç (ya da bağlantının bütün araçları) + koşullar (hepsi sağlanmalı) + sonuç. Sıraya göre **ilk eşleşen**
karar verir: `allow` istisnadır (sonrakiler atlanır, karar değişmez — onayı kaldırmaz), `approve` onay ister
(yalnızca yazma aracında), `deny` engeller. Kurallar izin katmanının kararını yalnızca daraltır (policy.apply_hooks).
"""
from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field
from uuid import UUID

from hisar_core import patterns
from hisar_core.errors import AppError

OPS = ("eq", "neq", "contains", "not_contains", "starts_with", "in", "not_in", "lte", "gte", "exists", "missing",
       "matches")
EFFECTS = ("allow", "approve", "deny")
CHANNELS = ("portal", "api", "embed", "preview", "eval")
ALL_TOOLS = "*"
CONDITIONS_MAX = 10
NAME_MAX, MESSAGE_MAX, FIELD_MAX, VALUE_MAX, LIST_MAX = 80, 300, 120, 200, 50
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


@dataclass(frozen=True)
class Verdict:
    rule: ToolRule | None
    effect: str | None         # None: hiçbir kural eşleşmedi
    warnings: tuple[str, ...] = field(default_factory=tuple)


# --- doğrulama -------------------------------------------------------------------------------------------------

def _text(raw: object, limit: int, what: str) -> str:
    value = " ".join(unicodedata.normalize("NFC", str(raw or "")).split())
    if len(value) > limit:
        raise AppError("tool_rule_invalid", 422, f"{what} en fazla {limit} karakter")
    return value


def clean_condition(c: Condition) -> Condition:
    path = _text(c.field, FIELD_MAX, "Alan")
    if not path or any(not part for part in path.split(".")):
        raise AppError("tool_rule_invalid", 422, "Alan adı boş olamaz (iç içe alanlar nokta ile: fields.project.key)")
    if c.op not in OPS:
        raise AppError("tool_rule_invalid", 422, f"Koşul: {', '.join(OPS)}")
    if c.op in ("exists", "missing"):
        return Condition(path, c.op, None)
    if c.op in ("in", "not_in"):
        items = c.value if isinstance(c.value, list) else [x for x in str(c.value or "").split(",")]
        values = [v for v in (_text(x, VALUE_MAX, "Değer") for x in items) if v]
        if not values or len(values) > LIST_MAX:
            raise AppError("tool_rule_invalid", 422, f"Liste 1–{LIST_MAX} değer olmalı")
        return Condition(path, c.op, values)
    value = _text(c.value, VALUE_MAX, "Değer")
    if not value:
        raise AppError("tool_rule_invalid", 422, "Değer boş olamaz")
    if c.op in ("lte", "gte"):
        try:
            float(value.replace(",", "."))
        except ValueError:
            raise AppError("tool_rule_invalid", 422, f"Sayı karşılaştırması için sayı gir: {value[:40]}") from None
    if c.op == "matches":
        try:
            value = patterns.check("re:" + value)[3:]
        except AppError as e:
            raise AppError("tool_rule_invalid", 422, e.message) from None
    return Condition(path, c.op, value)


def clean_rule(rule: ToolRule, write_tools: frozenset[str], known_tools: frozenset[str] | None) -> ToolRule:
    """`write_tools`: bağlantıda onaylı yazma için açık araçlar; `known_tools`: katalogdaki araçlar
    (None: denetlenmez)."""
    name = _text(rule.name, NAME_MAX, "Ad")
    if not name:
        raise AppError("tool_rule_invalid", 422, "Kurala bir ad ver")
    tool = _text(rule.tool, 200, "Araç") or ALL_TOOLS
    if tool != ALL_TOOLS and known_tools is not None and tool not in known_tools:
        raise AppError("tool_rule_invalid", 422, f"Bağlantıda böyle bir araç yok: {tool[:60]}")
    if rule.effect not in EFFECTS:
        raise AppError("tool_rule_invalid", 422, f"Sonuç: {', '.join(EFFECTS)}")
    if rule.effect == "approve" and tool != ALL_TOOLS and tool not in write_tools:
        raise AppError("tool_rule_invalid", 422, "Onay iste yalnızca onaylı yazma araçlarında kullanılabilir")
    if len(rule.conditions) > CONDITIONS_MAX:
        raise AppError("tool_rule_invalid", 422, f"En fazla {CONDITIONS_MAX} koşul")
    channels = tuple(dict.fromkeys(c for c in rule.channels if c))
    if any(c not in CHANNELS for c in channels):
        raise AppError("tool_rule_invalid", 422, f"Kanal: {', '.join(CHANNELS)}")
    return ToolRule(rule.id, name, rule.connection, tool, tuple(clean_condition(c) for c in rule.conditions),
                    rule.effect, _text(rule.message, MESSAGE_MAX, "Mesaj"), tuple(dict.fromkeys(rule.assistants)),
                    channels, bool(rule.enabled), rule.position)


# --- değerlendirme ---------------------------------------------------------------------------------------------

def _norm(value: object) -> str:
    text = value if isinstance(value, str) else patterns.as_text(value)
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


def _lookup(arguments: dict, path: str) -> object:
    current: object = arguments
    for part in path.split("."):
        if isinstance(current, dict) and part in current:
            current = current[part]
        elif isinstance(current, list) and part.isdigit() and int(part) < len(current):
            current = current[int(part)]
        else:
            return _MISSING
    return current


def condition_holds(c: Condition, arguments: dict) -> bool:
    value = _lookup(arguments, c.field)
    if c.op == "exists":
        return value is not _MISSING and value not in (None, "", [], {})
    if c.op == "missing":
        return value is _MISSING or value in (None, "", [], {})
    if value is _MISSING:
        return c.op in ("neq", "not_contains", "not_in")          # olmayan alan "eşit değil"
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
            return patterns.matches("re:" + str(c.value), value)
    return False


def applies(rule: ToolRule, connection: str, tool: str, assistant: str, channel: str) -> bool:
    return (rule.enabled and rule.connection == connection and rule.tool in (ALL_TOOLS, tool)
            and (not rule.assistants or assistant in rule.assistants)
            and (not rule.channels or channel in rule.channels))


def evaluate(rules: list[ToolRule] | tuple[ToolRule, ...], connection: str, tool: str, arguments: dict,
             assistant: str, channel: str, write: bool) -> Verdict:
    """Sıraya göre ilk eşleşen kural. Okuma aracında `approve` (onay akışı yok) `deny` sayılmaz, atlanır."""
    for rule in sorted(rules, key=lambda r: r.position):
        if not applies(rule, connection, tool, assistant, channel):
            continue
        if rule.effect == "approve" and not write:
            continue
        if all(condition_holds(c, arguments) for c in rule.conditions):
            return Verdict(rule, rule.effect)
    return Verdict(None, None)


def schema_warnings(rule: ToolRule, schema: dict | None) -> tuple[str, ...]:
    """Koşuldaki alan aracın girdi şemasında yoksa uyarı (engel değil: şema eksik olabilir)."""
    if not schema or rule.tool == ALL_TOOLS:
        return ()
    out = []
    for c in rule.conditions:
        node: object = schema
        for part in c.field.split("."):
            props = node.get("properties") if isinstance(node, dict) else None
            if not isinstance(props, dict) or part not in props:
                out.append(f"“{c.field}” aracın girdi şemasında yok")
                break
            node = props[part]
    return tuple(out)
