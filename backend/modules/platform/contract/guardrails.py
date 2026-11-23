"""Koruma kuralları (docs/03 › Koruma kuralları, ADR-019): KVKK paketi + kurumun kendi kuralları.
Sağlamalı desenler (TCKN, IBAN) ayrı bir `custom_code` koruyucusunda: sağlaması tutmayan sayı maskelenmez.

Uygulama LiteLLM içerik filtresinde (kiracı takımına bağlı politika). Bu modül saftır: ayarları
doğrular, LiteLLM parametrelerine çevirir ve "metni dene" önizlemesini LiteLLM'in kullandığı
aynı derleme kuralıyla (Python `re`, IGNORECASE, sırayla desenler sonra kelimeler) üretir.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field, replace
from typing import Any, Literal

from hisar_core.errors import AppError
from modules.platform.contract.guardrail_params import (
    Action,
    ChecksumParams,
    ContentFilterParams,
    GuardrailParams,
    PatternParam,
    WordParam,
)

RuleKind = Literal["keyword", "pattern"]
Checksum = Literal["tckn", "iban"]
ACTIONS = ("MASK", "BLOCK")
# LiteLLM 1.103'ün varsayılan etiketleri: içerik filtresi başlatıcısı `pattern_redaction_format` ve
# `keyword_redaction_tag` ayarlarını sınıfa geçirmiyor (ölçüldü, 2026-10-04). Önizleme gerçeğiyle aynı olsun
# diye varsayılanlar kullanılır ve bu ayarlar gönderilmez; LiteLLM düzeltirse burada birlikte değişir.
KEYWORD_TAG = "[KEYWORD_REDACTED]"
LABEL_FORMAT = "[{pattern_name}_REDACTED]"
PREVIEW_MAX = 4000
LABEL_MIN, LABEL_MAX = 2, 24
KEYWORD_MIN, KEYWORD_MAX = 2, 80
PATTERN_MIN, PATTERN_MAX = 3, 40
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
    checksum: Checksum | None = None     # varsa sağlaması tutmayan eşleşme maskelenmez (sagla koruyucusu)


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
    """Kurumun kuralı. `keyword`: sözcük/ifade (büyük/küçük harf duyarsız). `pattern`: `#` rakam, `?` harf,
    diğer karakterler aynen — ör. `PRJ-####`. Ham regex yok: tek bir hatalı desen paylaşılan geçidi
    kilitleyebilir (ReDoS); kalıptan üretilen desen iç içe niceleyici içermez."""
    kind: RuleKind
    label: str
    value: str
    action: Action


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
    if c.kind not in ("keyword", "pattern"):
        raise AppError("validation_error", 422, "Kural türü keyword ya da pattern olmalı")
    if c.action not in ACTIONS:
        raise AppError("validation_error", 422, "Eylem MASK ya da BLOCK olmalı")
    label = " ".join(c.label.split())
    if not LABEL_MIN <= len(label) <= LABEL_MAX or not pattern_name(label):
        raise AppError("validation_error", 422,
                       f"Etiket {LABEL_MIN}–{LABEL_MAX} karakter, en az bir harf ya da rakam içermeli")
    value = " ".join(c.value.split())
    if c.kind == "keyword":
        if not KEYWORD_MIN <= len(value) <= KEYWORD_MAX or "*" in value:
            raise AppError("validation_error", 422, f"Kelime {KEYWORD_MIN}–{KEYWORD_MAX} karakter olmalı, * içeremez")
    else:
        if not PATTERN_MIN <= len(value) <= PATTERN_MAX or not any(ch in "#?" for ch in value):
            raise AppError("validation_error", 422,
                           f"Kalıp {PATTERN_MIN}–{PATTERN_MAX} karakter olmalı ve en az bir # (rakam) "
                           "ya da ? (harf) içermeli")
    return CustomRule(c.kind, label, value, c.action)


def pattern_name(label: str) -> str:
    """Maskeleme etiketi: LiteLLM adı büyük harfe çevirir; Türkçe harfler önce sadeleşir (İ → I)."""
    ascii_ = unicodedata.normalize("NFKD", label.translate(_TR)).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9]+", "_", ascii_).strip("_").upper()[:24]


def template_regex(template: str) -> str:
    """`#` → rakam, `?` → harf, gerisi kaçışlı. Başta/sonda kelime sınırı; niceleyici iç içe değil."""
    body = "".join(r"\d" if ch == "#" else _LETTER if ch == "?" else re.escape(ch) for ch in template)
    return rf"(?<!\w){body}(?!\w)"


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


TCKN_DIGITS = 11


def tckn_valid(digits: str) -> bool:
    """T.C. kimlik no algoritması: 10. hane tek/çift hane toplamlarından, 11. hane ilk onun toplamından."""
    d = [int(c) for c in digits]
    if len(d) != TCKN_DIGITS or d[0] == 0:
        return False
    if ((d[0] + d[2] + d[4] + d[6] + d[8]) * 7 - (d[1] + d[3] + d[5] + d[7])) % 10 != d[9]:
        return False
    return sum(d[:10]) % 10 == d[10]


_IBAN_ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
IBAN_MIN_CHARS, IBAN_MOD, DECIMAL = 5, 97, 10      # ülke (2) + kontrol (2) + en az bir hane; mod-97


def iban_valid(iban: str) -> bool:
    """ISO 13616 mod-97: ilk dört karakter sona, harf → 10..35, kalan 1 olmalı (parça parça, büyük sayı yok)."""
    s = iban.replace(" ", "").upper()
    if len(s) < IBAN_MIN_CHARS or any(c not in _IBAN_ALPHABET for c in s):
        return False
    n = 0
    for c in s[4:] + s[:4]:
        v = _IBAN_ALPHABET.index(c)
        n = (n * 100 + v) % IBAN_MOD if v >= DECIMAL else (n * DECIMAL + v) % IBAN_MOD
    return n == 1


CHECKS = {"tckn": tckn_valid, "iban": iban_valid}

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
