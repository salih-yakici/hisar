"""Koruma kuralları (docs/03 › Koruma kuralları, ADR-019): KVKK paketi + kurumun kendi kuralları.

Uygulama LiteLLM içerik filtresinde (kiracı takımına bağlı politika). Bu modül saftır: ayarları
doğrular, LiteLLM parametrelerine çevirir ve "metni dene" önizlemesini LiteLLM'in kullandığı
aynı derleme kuralıyla (Python `re`, IGNORECASE, sırayla desenler sonra kelimeler) üretir.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field, replace
from typing import Literal

from hisar_core.errors import AppError

Action = Literal["MASK", "BLOCK"]
RuleKind = Literal["kelime", "kalip"]
ACTIONS = ("MASK", "BLOCK")
# LiteLLM 1.103'ün varsayılan etiketleri: içerik filtresi başlatıcısı `pattern_redaction_format` ve
# `keyword_redaction_tag` ayarlarını sınıfa geçirmiyor (ölçüldü, 2026-10-04). Önizleme gerçeğiyle aynı olsun
# diye varsayılanlar kullanılır ve bu ayarlar gönderilmez; LiteLLM düzeltirse burada birlikte değişir.
KEYWORD_TAG = "[KEYWORD_REDACTED]"
LABEL_FORMAT = "[{pattern_name}_REDACTED]"
PREVIEW_MAX = 4000
_LETTER = "[A-Za-zÇĞİÖŞÜçğıöşü]"
_TR = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")


@dataclass(frozen=True)
class Entity:
    """Paketteki hazır desen (catalog/guardrails/*.yaml)."""
    slug: str
    name: str
    label: str
    description: str
    pattern: str
    default_enabled: bool
    default_action: Action
    examples_match: tuple[str, ...] = ()
    examples_no_match: tuple[str, ...] = ()


@dataclass(frozen=True)
class Pack:
    version: int
    name: str
    description: str
    entities: tuple[Entity, ...]

    def entity(self, slug: str) -> Entity | None:
        return next((e for e in self.entities if e.slug == slug), None)


@dataclass(frozen=True)
class EntityRule:
    enabled: bool
    action: Action


@dataclass(frozen=True)
class CustomRule:
    """Kurumun kuralı. `kelime`: sözcük/ifade (büyük/küçük harf duyarsız). `kalip`: `#` rakam, `?` harf,
    diğer karakterler aynen — ör. `PRJ-####`. Ham regex yok: tek bir hatalı desen paylaşılan geçidi
    kilitleyebilir (ReDoS); kalıptan üretilen desen iç içe niceleyici içermez."""
    kind: RuleKind
    label: str
    value: str
    action: Action


@dataclass(frozen=True)
class GuardrailSettings:
    enabled: bool = False
    entities: dict[str, EntityRule] = field(default_factory=dict)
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

    def to_dict(self) -> dict:
        return {"enabled": self.enabled, "scan_output": self.scan_output, "scan_documents": self.scan_documents,
                "entities": {k: {"enabled": v.enabled, "action": v.action} for k, v in self.entities.items()},
                "custom": [{"kind": c.kind, "label": c.label, "value": c.value, "action": c.action}
                           for c in self.custom]}

    @staticmethod
    def from_dict(d: dict) -> GuardrailSettings:
        return GuardrailSettings(
            enabled=bool(d.get("enabled")), scan_output=bool(d.get("scan_output")),
            scan_documents=bool(d.get("scan_documents", True)),
            entities={k: EntityRule(bool(v["enabled"]), v["action"]) for k, v in (d.get("entities") or {}).items()},
            custom=tuple(CustomRule(c["kind"], c["label"], c["value"], c["action"]) for c in d.get("custom") or ()))

    def validated(self, pack: Pack, max_rules: int) -> GuardrailSettings:
        unknown = set(self.entities) - {e.slug for e in pack.entities}
        if unknown:
            raise AppError("validation_error", 422, f"Bilinmeyen desen: {', '.join(sorted(unknown))}")
        if any(r.action not in ACTIONS for r in self.entities.values()):
            raise AppError("validation_error", 422, "Eylem MASK ya da BLOCK olmalı")
        if len(self.custom) > max_rules:
            raise AppError("guardrail_rule_limit_reached", 409, f"Kural sınırı ({max_rules}) dolu")
        custom = tuple(_clean_rule(c) for c in self.custom)
        seen: set[tuple[str, str]] = set()
        for c in custom:
            key = (c.kind, c.value.casefold())
            if key in seen:
                raise AppError("validation_error", 422, f"Aynı kural iki kez eklenmiş: {c.value}")
            seen.add(key)
        return replace(self.with_pack(pack), custom=custom)

    def is_active(self) -> bool:
        return self.enabled and (any(r.enabled for r in self.entities.values()) or bool(self.custom))


def _clean_rule(c: CustomRule) -> CustomRule:
    if c.kind not in ("kelime", "kalip"):
        raise AppError("validation_error", 422, "Kural türü kelime ya da kalip olmalı")
    if c.action not in ACTIONS:
        raise AppError("validation_error", 422, "Eylem MASK ya da BLOCK olmalı")
    label = " ".join(c.label.split())
    if not 2 <= len(label) <= 24 or not pattern_name(label):
        raise AppError("validation_error", 422, "Etiket 2–24 karakter, en az bir harf ya da rakam içermeli")
    value = " ".join(c.value.split())
    if c.kind == "kelime":
        if not 2 <= len(value) <= 80 or "*" in value:
            raise AppError("validation_error", 422, "Kelime 2–80 karakter olmalı, * içeremez")
    else:
        if not 3 <= len(value) <= 40 or not any(ch in "#?" for ch in value):
            raise AppError("validation_error", 422,
                           "Kalıp 3–40 karakter olmalı ve en az bir # (rakam) ya da ? (harf) içermeli")
    return CustomRule(c.kind, label, value, c.action)


def pattern_name(label: str) -> str:
    """Maskeleme etiketi: LiteLLM adı büyük harfe çevirir; Türkçe harfler önce sadeleşir (İ → I)."""
    ascii_ = unicodedata.normalize("NFKD", label.translate(_TR)).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9]+", "_", ascii_).strip("_").upper()[:24]


def template_regex(template: str) -> str:
    """`#` → rakam, `?` → harf, gerisi kaçışlı. Başta/sonda kelime sınırı; niceleyici iç içe değil."""
    body = "".join(r"\d" if ch == "#" else _LETTER if ch == "?" else re.escape(ch) for ch in template)
    return rf"(?<!\w){body}(?!\w)"


def litellm_params(settings: GuardrailSettings, pack: Pack) -> dict | None:
    """LiteLLM `litellm_content_filter` parametreleri. Etkin kural yoksa None (politika bağı kaldırılır)."""
    if not settings.is_active():
        return None
    patterns = [{"pattern_type": "regex", "name": e.label, "pattern": e.pattern,
                 "action": settings.entities[e.slug].action}
                for e in pack.entities if settings.entities.get(e.slug, EntityRule(False, "MASK")).enabled]
    patterns += [{"pattern_type": "regex", "name": pattern_name(c.label), "pattern": template_regex(c.value),
                  "action": c.action} for c in settings.custom if c.kind == "kalip"]
    words = [{"keyword": c.value.lower(), "action": c.action} for c in settings.custom if c.kind == "kelime"]
    return {
        "guardrail": "litellm_content_filter",
        "mode": ["pre_call", "post_call"] if settings.scan_output else ["pre_call"],
        "default_on": False,                       # yalnızca politikası bağlı takımda çalışır
        "patterns": patterns or None,
        "blocked_words": words or None,
        "skip_system_message_in_guardrail": True,  # asistan talimatı kurumun kendi metni
        "skip_tool_message_in_guardrail": not settings.scan_documents,
    }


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
    params = litellm_params(settings, pack)
    if params is None:
        return Preview(text, None, ())
    findings: list[Finding] = []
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
