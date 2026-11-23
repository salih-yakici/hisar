"""Kurum kurallarının doğrulaması (ADR-049): portalda kayıt öncesi. Biçim ve değerlendirme sözleşmede."""
from __future__ import annotations

from typing import Any
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.text import normalize_text
from modules.connections.contract import (
    ALL_TOOLS,
    APPROVERS_MAX,
    AUTO_CHANNELS,
    CHANNELS,
    CONDITIONS_MAX,
    EFFECTS,
    FIELD_MAX,
    LIST_MAX,
    MESSAGE_MAX,
    OPS,
    RULE_NAME_MAX,
    VALUE_MAX,
    Condition,
    ToolRule,
)
from modules.connections.domain.json_shapes import is_array, is_object
from modules.evaluation.contract import pattern_check


def _text(raw: object, limit: int, what: str) -> str:
    value = normalize_text(raw)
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
        items = c.value if is_array(c.value) else [x for x in str(c.value or "").split(",")]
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
            value = pattern_check("re:" + value)[3:]
        except AppError as e:
            raise AppError("tool_rule_invalid", 422, e.message) from None
    return Condition(path, c.op, value)


def clean_rule(rule: ToolRule, write_tools: frozenset[str], known_tools: frozenset[str] | None) -> ToolRule:
    """`write_tools`: bağlantıda onaylı yazma için açık araçlar; `known_tools`: katalogdaki araçlar
    (None: denetlenmez)."""
    name = _text(rule.name, RULE_NAME_MAX, "Ad")
    if not name:
        raise AppError("tool_rule_invalid", 422, "Kurala bir ad ver")
    tool = _text(rule.tool, 200, "Araç") or ALL_TOOLS
    if tool != ALL_TOOLS and known_tools is not None and tool not in known_tools:
        raise AppError("tool_rule_invalid", 422, f"Bağlantıda böyle bir araç yok: {tool[:60]}")
    if rule.effect not in EFFECTS:
        raise AppError("tool_rule_invalid", 422, f"Sonuç: {', '.join(EFFECTS)}")
    if rule.effect in ("approve", "second") and tool != ALL_TOOLS and tool not in write_tools:
        raise AppError("tool_rule_invalid", 422,
                       "Onay iste ve İkinci kişi onaylar yalnızca onaylı yazma araçlarında kullanılabilir")
    approvers = _approvers(rule) if rule.effect == "second" else ()
    if len(rule.conditions) > CONDITIONS_MAX:
        raise AppError("tool_rule_invalid", 422, f"En fazla {CONDITIONS_MAX} koşul")
    channels = tuple(dict.fromkeys(c for c in rule.channels if c))
    if any(c not in CHANNELS for c in channels):
        raise AppError("tool_rule_invalid", 422, f"Kanal: {', '.join(CHANNELS)}")
    if rule.effect == "auto":
        # ADR-049 eki: onayı kaldıran tek sonuç — tek araç (bütün araçlar değil), onaylı yazma aracı, yalnızca görev
        if tool == ALL_TOOLS or tool not in write_tools:
            raise AppError("tool_rule_invalid", 422,
                           "“Görevde kendisi yapsın” yalnızca tek bir onaylı yazma aracında kullanılabilir")
        if channels and channels != AUTO_CHANNELS:
            raise AppError("tool_rule_invalid", 422, "“Görevde kendisi yapsın” yalnızca görev kanalında geçerli")
        channels = AUTO_CHANNELS
    return ToolRule(rule.id, name, rule.connection, tool, tuple(clean_condition(c) for c in rule.conditions),
                    rule.effect, _text(rule.message, MESSAGE_MAX, "Mesaj"), tuple(dict.fromkeys(rule.assistants)),
                    channels, bool(rule.enabled), rule.position, approvers)


def _approvers(rule: ToolRule) -> tuple[str, ...]:
    """Kuralda seçilen onaylayıcılar (kullanıcı kimliği); kurumun yöneticisi mi, serviste denetlenir."""
    out = tuple(dict.fromkeys(str(a).strip().lower() for a in rule.approvers if str(a).strip()))
    if len(out) > APPROVERS_MAX:
        raise AppError("tool_rule_invalid", 422, f"En fazla {APPROVERS_MAX} onaylayıcı")
    for a in out:
        try:
            UUID(a)
        except ValueError:
            raise AppError("tool_rule_invalid", 422, "Onaylayıcı geçersiz") from None
    return out


# --- değerlendirme ---------------------------------------------------------------------------------------------


def schema_warnings(rule: ToolRule, schema: dict[str, Any] | None) -> tuple[str, ...]:
    """Koşuldaki alan aracın girdi şemasında yoksa uyarı (engel değil: şema eksik olabilir)."""
    if not schema or rule.tool == ALL_TOOLS:
        return ()
    out: list[str] = []
    for c in rule.conditions:
        node: object = schema
        for part in c.field.split("."):
            props = node.get("properties") if is_object(node) else None
            if not is_object(props) or part not in props:
                out.append(f"“{c.field}” aracın girdi şemasında yok")
                break
            node = props[part]
    return tuple(out)
