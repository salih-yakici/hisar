"""Kurum SSO'sunun grup eşlemesi — saf kurallar (YT2 K7, YT3 K5): Keycloak IdP eşleyicisinin biçimi, kural listesi
(öznitelik + değer, VE; kurallar VEYA; `*` joker), sınırlar. Sağlayıcı ayarı ve sihirbaz `domain/sso.py`'de."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from hisar_core.errors import AppError
from hisar_core.text import ASCII_SPACE, has_control_chars
from modules.platform.domain.sso import GROUP_CLAIM_KEY, Protocol

# --- SSO grup eşlemesi (YT2 K7): Keycloak'ın kendi IdP eşleyicisi ------------------------------------------------
#
# OIDC "Advanced Claim to Group" (`oidc-advanced-group-idp-mapper`), SAML "Advanced Attribute to Group"
# (`saml-advanced-group-idp-mapper`); Keycloak 26.8.3 kaynağında doğrulandı (services/.../broker/oidc/mappers/
# AdvancedClaimToGroupMapper.java, .../saml/mappers/AdvancedAttributeToGroupMapper.java, AbstractClaimToGroupMapper):
# - talep / öznitelik dizi ise öğelerden biri eşleşirse uyar (`AbstractClaimMapper.valueEquals` List dalı);
# - grup yolu `group` ayarında (`ConfigConstants.GROUP`), `findGroupByPath` ile çözülür;
# - eşleşme listesi `[{key, value}]` JSON'u (`MapperTypeSerializer`); bir eşleyicideki bütün çiftler uymalı (VE);
#   aynı gruba birden çok eşleyici VEYA'dır (`context.hasMapperAssignedGroup`);
# - `are.claim.values.regex` / `are.attribute.values.regex` açıksa değerler düzenli ifade, tam eşleşme
#   (`RegexUtils.valueMatchesRegex` → `String.matches`); eşleyicinin bütün değerleri için;
# - OIDC talep adında `.` iç içe talebi gösterir (`address.locality`), düz nokta `\.`; SAML öznitelik adı ya da
#   kolay adıyla eşleşir;
# - senkron kipi sağlayıcıdan (FORCE): her girişte uyan gruba girer, uymayan eşleyicinin grubundan çıkar — SSO
#   eşlemesi olan grubun SSO'lu üyeliğini sağlayıcı yönetir;
# - 26.8'den beri temsildeki `identityProviderAlias` yoldaki sağlayıcıyla aynı olmalı ve hedef grup Keycloak yönetim
#   rolü taşıyamaz (`IdentityProviderResource.validateMapperAdminRoleMapping`); gruplarımız yalnızca portal rolü taşır.
#
# YT3 K5: grubun eşlemesi kural listesidir; kural = eşleyici (koşullar VE), kurallar VEYA. Koşul öznitelik adı +
# değer; değerde `*` joker (kuralın eşleyicisi düzenli ifadeye geçer, değer kaçışlanır). YT2'nin değer listesi
# onaylı grup talebinde tek koşullu kurallardır (saklanan biçim aynı: eşleyici başına tek çift).

_GROUP_MAPPERS = {Protocol.OIDC: ("oidc-advanced-group-idp-mapper", "claims", "are.claim.values.regex"),
                  Protocol.SAML: ("saml-advanced-group-idp-mapper", "attributes", "are.attribute.values.regex")}
_GROUP_KINDS = {kind: (key, regex) for kind, key, regex in _GROUP_MAPPERS.values()}
WILDCARD = "*"
SSO_TEXT_MAX = 200


@dataclass(frozen=True)
class SsoLink:
    """Keycloak'ta çalışan kurum sağlayıcısının grup eşlemesi için gerekeni: protokol ve onaylı grup talebi."""

    protocol: Protocol
    claim: str


@dataclass(frozen=True, order=True)
class SsoCondition:
    """Sağlayıcının talebi / özniteliği (`claim`) bu değeri taşır; `value`'da `*` joker."""

    claim: str
    value: str


SsoRule = tuple[SsoCondition, ...]          # koşullar VE (bir Keycloak eşleyicisi)


@dataclass(frozen=True)
class GroupSso:
    """Bir grubun SSO eşlemesi: `available` = kurumun canlı SSO'su Keycloak'ta (değilse eşleme yazılamaz).
    `values`: onaylı grup talebindeki tek koşullu, jokersiz kurallar (YT2 görünümü); `rules` hepsi."""

    available: bool
    claim: str | None
    values: tuple[str, ...]
    max_values: int                  # group_sso_values_max: grup başına kural (eşleyici)
    rules: tuple[SsoRule, ...] = ()
    max_conditions: int = 0          # group_sso_rules_max: kuralda koşul


def sso_link(idp: dict[str, Any]) -> SsoLink | None:
    """Keycloak sağlayıcı temsilinden; onaylı grup talebi kaydı yoksa None (eşleme yazılamaz)."""
    try:
        protocol = Protocol(idp.get("providerId"))
    except ValueError:
        return None
    config: dict[str, Any] = idp.get("config") or {}
    claim = config.get(GROUP_CLAIM_KEY)
    return SsoLink(protocol, claim) if claim else None


def _clean_text(raw: str, label: str) -> str:
    text = raw.strip()
    if not text or len(text) > SSO_TEXT_MAX or has_control_chars(text):
        raise AppError("validation_error", 422, f"SSO {label} 1–{SSO_TEXT_MAX} karakter olmalı")
    return text


def clean_group_values(raw: list[str], max_values: int) -> tuple[str, ...]:
    """Sağlayıcının grup değerleri (ör. Entra grup kimliği, AD grup adı): sıralı, tekil; en çok `max_values`
    (`group_sso_values_max`)."""
    values = tuple(sorted({v.strip() for v in raw if v.strip()}))
    if len(values) > max_values:
        raise AppError("validation_error", 422, f"Grup başına en fazla {max_values} SSO değeri")
    if any(len(v) > SSO_TEXT_MAX or any(ord(c) < ASCII_SPACE for c in v) for v in values):
        raise AppError("validation_error", 422, "SSO değeri en fazla 200 karakter olmalı")
    return values


def clean_rules(raw: list[list[tuple[str, str]]], max_rules: int, max_conditions: int) -> tuple[SsoRule, ...]:
    """Kural listesi: koşullar kural içinde tekil ve sıralı, boş kural yok; kurallar tekil ve sıralı. Grup başına en
    çok `max_rules` kural (`group_sso_values_max`), kuralda en çok `max_conditions` koşul (`group_sso_rules_max`)."""
    rules: set[SsoRule] = set()
    for conditions in raw:
        rule = tuple(sorted({SsoCondition(_clean_text(c, "öznitelik adı"), _clean_text(v, "değeri"))
                             for c, v in conditions}))
        if not rule:
            raise AppError("validation_error", 422, "SSO kuralında en az bir koşul olmalı")
        if len(rule) > max_conditions:
            raise AppError("validation_error", 422, f"SSO kuralında en fazla {max_conditions} koşul")
        rules.add(rule)
    if len(rules) > max_rules:
        raise AppError("validation_error", 422, f"Grup başına en fazla {max_rules} SSO kuralı")
    return tuple(sorted(rules))


def value_rules(claim: str, values: tuple[str, ...]) -> tuple[SsoRule, ...]:
    """YT2 değerleri: onaylı grup talebinde tek koşullu kurallar."""
    return tuple((SsoCondition(claim, v),) for v in values)


def is_value_rule(rule: SsoRule, claim: str) -> bool:
    return len(rule) == 1 and rule[0].claim == claim and WILDCARD not in rule[0].value


def relink(rules: tuple[SsoRule, ...], old_claim: str | None, new_claim: str) -> tuple[SsoRule, ...]:
    """Sağlayıcı yeniden onaylanıp grup talebi değişince eski grup talebindeki koşullar yenisine geçer; başka
    özniteliklerin koşulları olduğu gibi kalır."""
    if not old_claim or old_claim == new_claim:
        return rules
    return tuple(tuple(sorted(SsoCondition(new_claim if c.claim == old_claim else c.claim, c.value) for c in r))
                 for r in rules)


def _to_regex(value: str) -> str:
    """Joker → Java düzenli ifadesi (tam eşleşme); geri kalan kaçışlanır (`re.escape` harf / rakam kaçışlamaz:
    Java'da ters bölüden sonraki harf olmayan karakter düz karakterdir)."""
    return ".*".join(re.escape(part) for part in value.split(WILDCARD))


def _from_regex(regex: str) -> str:
    """`_to_regex`'in tersi: kaçışlı karakter düz, `.*` joker."""
    out: list[str] = []
    i = 0
    while i < len(regex):
        if regex[i] == "\\" and i + 1 < len(regex):
            out.append(regex[i + 1])
            i += 2
        elif regex.startswith(".*", i):
            out.append(WILDCARD)
            i += 2
        else:
            out.append(regex[i])
            i += 1
    return "".join(out)


def is_group_mapper(mapper: dict[str, Any]) -> bool:
    return mapper.get("identityProviderMapper") in _GROUP_KINDS


def mapper_group(mapper: dict[str, Any]) -> str:
    config: dict[str, Any] = mapper.get("config") or {}
    return str(config.get("group", "")).removeprefix("/")


def mapper_rule(mapper: dict[str, Any]) -> SsoRule:
    """Eşleyicinin koşulları (bizim yazdığımız ve YT2'nin tek çiftli biçimi; düzenli ifade jokere döner)."""
    key, regex = _GROUP_KINDS[mapper["identityProviderMapper"]]
    config: dict[str, Any] = mapper.get("config") or {}
    raw = config.get(key) or "[]"
    pairs: list[dict[str, Any]] = json.loads(raw) if isinstance(raw, str) else raw
    as_regex = str(config.get(regex, "false")).lower() == "true"
    return tuple(sorted(SsoCondition(str(p["key"]), _from_regex(str(p["value"])) if as_regex else str(p["value"]))
                        for p in pairs if p.get("key") and p.get("value")))


def group_rules(mappers: list[dict[str, Any]]) -> dict[str, tuple[SsoRule, ...]]:
    """Sağlayıcının eşleyicilerinden grup → kurallar."""
    out: dict[str, set[SsoRule]] = {}
    for m in mappers:
        if is_group_mapper(m) and (rule := mapper_rule(m)):
            out.setdefault(mapper_group(m), set()).add(rule)
    return {g: tuple(sorted(r)) for g, r in out.items()}


def group_mappers(alias: str, link: SsoLink, rules: dict[str, tuple[SsoRule, ...]]) -> list[dict[str, Any]]:
    """Grup başına, kural başına bir eşleyici; jokerli kuralda değerler düzenli ifade; senkron kipi sağlayıcıdan
    (INHERIT → FORCE)."""
    kind, key, regex = _GROUP_MAPPERS[link.protocol]
    out: list[dict[str, Any]] = []
    for group, group_rules_ in sorted(rules.items()):
        for i, rule in enumerate(group_rules_):
            wild = any(WILDCARD in c.value for c in rule)
            pairs = [{"key": c.claim, "value": _to_regex(c.value) if wild else c.value} for c in rule]
            out.append({"name": f"grup:{group}:{i}", "identityProviderAlias": alias, "identityProviderMapper": kind,
                        "config": {"syncMode": "INHERIT", "group": f"/{group}", regex: "true" if wild else "false",
                                   key: json.dumps(pairs, ensure_ascii=False)}})
    return out
