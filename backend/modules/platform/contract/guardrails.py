"""Koruma kuralları (docs/03 › Koruma kuralları, ADR-019): KVKK paketi + kurumun kendi kuralları.
Sağlamalı desenler (TCKN, IBAN) ayrı bir `custom_code` koruyucusunda: sağlaması tutmayan sayı maskelenmez.

Uygulama LiteLLM içerik filtresinde (kiracı takımına bağlı politika). Bu modül saftır: ayarları
doğrular, LiteLLM parametrelerine çevirir ve "metni dene" önizlemesini LiteLLM'in kullandığı
aynı derleme kuralıyla (Python `re`, IGNORECASE, sırayla desenler sonra kelimeler) üretir.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from typing import Any

from hisar_core.errors import AppError
from modules.guard.contract import (
    ACTIONS,
    CHECKS,
    CustomRule,
    Entity,
    EntityRule,
    Pack,
    clean_rule,
    pattern_name,
    template_regex,
)
from modules.platform.contract.guardrail_params import (
    Action,
    ChecksumParams,
    ContentFilterParams,
    GuardrailParams,
    PatternParam,
    WordParam,
)

# LiteLLM 1.103'ün varsayılan etiketleri: içerik filtresi başlatıcısı `pattern_redaction_format` ve
# `keyword_redaction_tag` ayarlarını sınıfa geçirmiyor (ölçüldü, 2026-10-04). Önizleme gerçeğiyle aynı olsun
# diye varsayılanlar kullanılır ve bu ayarlar gönderilmez; LiteLLM düzeltirse burada birlikte değişir.
KEYWORD_TAG = "[KEYWORD_REDACTED]"
LABEL_FORMAT = "[{pattern_name}_REDACTED]"
PREVIEW_MAX = 4000


@dataclass(frozen=True)
class GuardrailSettings:
    enabled: bool = False
    entities: dict[str, EntityRule] = field(default_factory=dict[str, EntityRule])
    custom: tuple[CustomRule, ...] = ()
    scan_output: bool = False          # model cevabını da tara (post_call)
    scan_documents: bool = True        # araç sonuçlarını (doküman parçaları) da tara

    @staticmethod
    def defaults(pack: Pack) -> GuardrailSettings:
        return GuardrailSettings(entities={e.slug: EntityRule(e.default_enabled, e.default_action)
                                           for e in pack.entities})

    def with_pack(self, pack: Pack) -> GuardrailSettings:
        """Pakete sonradan eklenen desen varsayılanıyla görünür; paketten çıkan sessizce düşer."""
        merged = {e.slug: self.entities.get(e.slug, EntityRule(e.default_enabled, e.default_action))
                  for e in pack.entities}
        return replace(self, entities=merged)

    def to_dict(self) -> dict[str, object]:
        return {"enabled": self.enabled, "scan_output": self.scan_output, "scan_documents": self.scan_documents,
                "entities": {k: {"enabled": v.enabled, "action": v.action} for k, v in self.entities.items()},
                "custom": [{"kind": c.kind, "label": c.label, "value": c.value, "action": c.action}
                           for c in self.custom]}

    @staticmethod
    def from_dict(d: dict[str, Any]) -> GuardrailSettings:
        """`to_dict`'in yazdığı JSON (tenant_guardrails.settings)."""
        entities: dict[str, dict[str, Any]] = d.get("entities") or {}
        custom: list[dict[str, Any]] = d.get("custom") or []
        return GuardrailSettings(
            enabled=bool(d.get("enabled")), scan_output=bool(d.get("scan_output")),
            scan_documents=bool(d.get("scan_documents", True)),
            entities={k: EntityRule(bool(v["enabled"]), v["action"]) for k, v in entities.items()},
            custom=tuple(CustomRule(c["kind"], c["label"], c["value"], c["action"]) for c in custom))

    def validated(self, pack: Pack, max_rules: int) -> GuardrailSettings:
        unknown = set(self.entities) - {e.slug for e in pack.entities}
        if unknown:
            raise AppError("validation_error", 422, f"Bilinmeyen desen: {', '.join(sorted(unknown))}")
        if any(r.action not in ACTIONS for r in self.entities.values()):
            raise AppError("validation_error", 422, "Eylem MASK ya da BLOCK olmalı")
        if len(self.custom) > max_rules:
            raise AppError("guardrail_rule_limit_reached", 409, f"Kural sınırı ({max_rules}) dolu")
        custom = tuple(clean_rule(c) for c in self.custom)
        seen: set[tuple[str, str]] = set()
        for c in custom:
            key = (c.kind, c.value.casefold())
            if key in seen:
                raise AppError("validation_error", 422, f"Aynı kural iki kez eklenmiş: {c.value}")
            seen.add(key)
        return replace(self.with_pack(pack), custom=custom)

    def is_active(self) -> bool:
        return self.enabled and (any(r.enabled for r in self.entities.values()) or bool(self.custom))


def litellm_params(settings: GuardrailSettings, pack: Pack) -> ContentFilterParams | None:
    """LiteLLM `litellm_content_filter` parametreleri. Etkin kural yoksa None (politika bağı kaldırılır)."""
    if not settings.is_active():
        return None
    patterns = [PatternParam(pattern_type="regex", name=e.label, pattern=e.pattern,
                             action=settings.entities[e.slug].action)
                for e in _enabled(settings, pack) if e.checksum is None]
    patterns += [PatternParam(pattern_type="regex", name=pattern_name(c.label), pattern=template_regex(c.value),
                              action=c.action) for c in settings.custom if c.kind == "pattern"]
    words = [WordParam(keyword=c.value.lower(), action=c.action) for c in settings.custom if c.kind == "keyword"]
    if not patterns and not words:
        return None
    return {
        "guardrail": "litellm_content_filter",
        "mode": ["pre_call", "post_call"] if settings.scan_output else ["pre_call"],
        "default_on": False,                       # yalnızca politikası bağlı takımda çalışır
        "patterns": patterns or None,
        "blocked_words": words or None,
        "skip_system_message_in_guardrail": True,  # asistan talimatı kurumun kendi metni
        "skip_tool_message_in_guardrail": not settings.scan_documents,
    }


def _enabled(settings: GuardrailSettings, pack: Pack) -> list[Entity]:
    return [e for e in pack.entities if settings.entities.get(e.slug, EntityRule(False, "MASK")).enabled]



# LiteLLM `custom_code` koruyucusunun gövdesi (RestrictedPython; import yok, yalnızca LiteLLM ilkelleri; `sum`, `any`
# gibi yerleşikler yok — canlı denendi).
# Sağlama fonksiyonları yukarıdakilerin aynısı; eşitliği test eder (test_checksum_code_matches_preview).
# Değer ileti/kayda yazılmaz, yalnızca etiket.
_CHECKSUM_CODE = """ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
RULES = __RULES__


TCKN_DIGITS = 11


def tckn_valid(digits):
    d = [int(c) for c in digits]
    if len(d) != 11 or d[0] == 0:
        return False
    if ((d[0] + d[2] + d[4] + d[6] + d[8]) * 7 - (d[1] + d[3] + d[5] + d[7])) % 10 != d[9]:
        return False
    total = 0
    for x in d[:10]:
        total = total + x
    return total % 10 == d[10]


def iban_valid(iban):
    s = iban.replace(" ", "").upper()
    if len(s) < 5:
        return False
    for c in s:
        if c not in ALPHABET:
            return False
    n = 0
    for c in s[4:] + s[:4]:
        v = ALPHABET.index(c)
        if v > 9:
            n = (n * 100 + v) % 97
        else:
            n = (n * 10 + v) % 97
    return n == 1


def valid(kind, value):
    if kind == "tckn":
        return tckn_valid(value)
    return iban_valid(value)


def apply_guardrail(inputs, request_data, input_type):
    texts = []
    changed = False
    for text in inputs["texts"]:
        for rule in RULES:
            for found in regex_find_all(text, rule[1], 2):
                if valid(rule[2], found):
                    if rule[3] == "BLOCK":
                        return block("Content blocked: " + rule[0])
                    text = text.replace(found, "[" + rule[0] + "_REDACTED]")
                    changed = True
        texts.append(text)
    if changed:
        return modify(texts=texts)
    return allow()
"""


def checksum_rules(settings: GuardrailSettings, pack: Pack) -> list[tuple[str, str, str, Action]]:
    if not settings.is_active():
        return []
    return [(e.label, e.pattern, e.checksum, settings.entities[e.slug].action)
            for e in _enabled(settings, pack) if e.checksum is not None]


def checksum_params(settings: GuardrailSettings, pack: Pack) -> ChecksumParams | None:
    """Sağlamalı desenler (TCKN, IBAN) için `custom_code` koruyucusu; kod bizim, kurum yalnızca eylemi seçer.
    İçerik filtresinden önce çalışır gibi düşünülmez: ikisi ayrı şeyi maskeler."""
    rules = checksum_rules(settings, pack)
    if not rules:
        return None
    return {
        "guardrail": "custom_code",
        "mode": ["pre_call", "post_call"] if settings.scan_output else ["pre_call"],
        "default_on": False,
        "custom_code": _CHECKSUM_CODE.replace("__RULES__", repr([list(r) for r in rules])),
        "skip_system_message_in_guardrail": True,
        "skip_tool_message_in_guardrail": not settings.scan_documents,
    }


def litellm_guardrails(settings: GuardrailSettings, pack: Pack) -> dict[str, GuardrailParams | None]:
    """Kurumun koruyucuları ad ekine göre: "" içerik filtresi, "-sagla" sağlama. None → bağ kaldırılır."""
    return {"": litellm_params(settings, pack), "-sagla": checksum_params(settings, pack)}


@dataclass(frozen=True)
class Finding:
    label: str
    count: int
    action: Action


@dataclass(frozen=True)
class Preview:
    text: str
    blocked_by: str | None
    findings: tuple[Finding, ...]


def preview(settings: GuardrailSettings, pack: Pack, text: str) -> Preview:
    """LiteLLM içerik filtresinin sırası: desenler (paket sırası, sonra kalıplar), sonra kelimeler.
    BLOCK eşleşmesi metni değiştirmez, ilk engelleyen kural döner. Kapalıysa metin aynen."""
    if len(text) > PREVIEW_MAX:
        raise AppError("validation_error", 422, f"Metin en fazla {PREVIEW_MAX} karakter")
    findings: list[Finding] = []
    text, blocked = _checksum_stage(settings, pack, text, findings)
    if blocked is not None:
        return blocked
    params = litellm_params(settings, pack)
    if params is None:
        return Preview(text, None, tuple(findings))
    return _litellm_stage(params, text, findings)


def _checksum_stage(settings: GuardrailSettings, pack: Pack, text: str,
                    findings: list[Finding]) -> tuple[str, Preview | None]:
    for label, pattern, kind, act in checksum_rules(settings, pack):
        regex = re.compile(pattern, re.IGNORECASE)
        found = [m for m in regex.findall(text) if CHECKS[kind](m)]
        if not found:
            continue
        if act == "BLOCK":
            return text, Preview(text, label, (*findings, Finding(label, len(found), "BLOCK")))
        for m in found:
            text = text.replace(m, LABEL_FORMAT.format(pattern_name=label))
        findings.append(Finding(label, len(found), "MASK"))
    return text, None


def _litellm_stage(params: ContentFilterParams, text: str, findings: list[Finding]) -> Preview:
    for p in params["patterns"] or ():
        regex = re.compile(p["pattern"], re.IGNORECASE)
        count = len(regex.findall(text))
        if not count:
            continue
        if p["action"] == "BLOCK":
            return Preview(text, p["name"], (*findings, Finding(p["name"], count, "BLOCK")))
        tag = LABEL_FORMAT.format(pattern_name=p["name"].upper())
        text = regex.sub(lambda _m, tag=tag: tag, text)
        findings.append(Finding(p["name"], count, "MASK"))
    for w in params["blocked_words"] or ():
        regex = re.compile(re.escape(w["keyword"]), re.IGNORECASE)
        count = len(regex.findall(text))
        if not count:
            continue
        if w["action"] == "BLOCK":
            return Preview(text, w["keyword"], (*findings, Finding(w["keyword"], count, "BLOCK")))
        text = regex.sub(lambda _m: KEYWORD_TAG, text)
        findings.append(Finding(w["keyword"], count, "MASK"))
    return Preview(text, None, tuple(findings))
