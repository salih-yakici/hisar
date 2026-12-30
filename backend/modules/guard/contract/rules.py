"""Koruma kurallarının saf ilkeleri (docs/03 › Koruma kuralları, ADR-019, KS): KVKK paketi desenleri, kurumun
kendi kuralı (kelime / kalıp), kalıp → desen, maskeleme etiketi ve sağlama (TCKN, IBAN).

Saf kural motoru `evaluate_rules` da burada (sözleşmeden dışa açık: saklama maskesi, ölçüm betiği, guard alanı).
Sıra bugünkü LiteLLM içerik filtresininki: sağlamalı varlık → desen varlık (paket sırası) → özel kalıp → özel kelime;
kelimede engel, gizlemeden önce (AHD). Bu öncelik yalnızca kelime kuralları arasında: kişisel veri ve kalıp gizlemesi
kelime engelinden önce çalışır. İlk engelleyen kural döner, engel metni değiştirmez. Bu dosya yan etkisizdir.
"""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal, Protocol

from hisar_core.errors import AppError

Action = Literal["MASK", "BLOCK"]
RuleKind = Literal["keyword", "pattern"]
Checksum = Literal["tckn", "iban"]
ACTIONS = ("MASK", "BLOCK")
LABEL_MIN, LABEL_MAX = 2, 24
KEYWORD_MIN, KEYWORD_MAX = 2, 80
PATTERN_MIN, PATTERN_MAX = 3, 40
# LiteLLM 1.103'ün varsayılan etiketleri (ölçüldü, 2026-10-04): maske biçimi bugünküyle aynı kalır (davranışsız geçiş)
KEYWORD_TAG = "[KEYWORD_REDACTED]"
LABEL_FORMAT = "[{pattern_name}_REDACTED]"
KEYWORD_BLOCK_LABEL = "word"          # kelime engelinin geçit etiketi (`Content blocked: word`), kelime değil
HIDDEN = "\x00"                       # `mask_spans`: bulunmuş yer; hiçbir desenin karakteri değil
OUTPUT_SIDE = "output"                # `Side.OUTPUT` değeri (types.py bu dosyayı içe aktarır; ters yön döngü olurdu)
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


def clean_rule(c: CustomRule) -> CustomRule:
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


def keyword_regex(value: str) -> str:
    """Kelime kuralı, kaçışlı ve küçültülmeden: `"İ".lower()` iki karaktere (i + U+0307) ayrılır ve "İHALE" kuralı
    olağan yazımları kaçırır; harf duyarsızlığı `re.IGNORECASE`'de. Birleşik noktalı yazım da yakalanır."""
    return re.escape(value).replace("İ", "İ\u0307?")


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


class RuleSet(Protocol):
    """`evaluate_rules`'un okuduğu kural alanları (guard `Rules` bunu karşılar)."""
    @property
    def entities(self) -> Mapping[str, EntityRule]: ...
    @property
    def custom(self) -> tuple[CustomRule, ...]: ...
    @property
    def scan_output(self) -> bool: ...


@dataclass(frozen=True)
class RuleFinding:
    """`label`: bugünkü önizlemenin gösterdiği ad (varlık etiketi, kalıp adı, kelimede kelimenin kendisi — yalnızca
    kuralı yazan yönetici görür). `tag`: saklanabilir / loglanabilir etiket (varlık etiketi ya da özel kuralın
    etiketi; kural değeri değil). `entity`: paket varlığı mı, kurumun özel kuralı mı."""
    label: str
    count: int
    action: Action
    tag: str
    entity: bool
    keyword: bool = False

    @property
    def block_label(self) -> str:
        """Geçitteki engel iletisinin etiketi (`Content blocked: <etiket>`)."""
        return KEYWORD_BLOCK_LABEL if self.keyword else self.tag


@dataclass(frozen=True)
class RuleResult:
    text: str
    blocked: RuleFinding | None
    findings: tuple[RuleFinding, ...]

    @property
    def blocked_by(self) -> str | None:
        return self.blocked.label if self.blocked else None


@dataclass(frozen=True)
class _Stage:
    """Sırayla uygulanan tek kural: bulduklarını (`find`) maskeler ya da ilk engelde durur."""
    regex: re.Pattern[str]
    action: Action
    label: str              # önizleme adı
    tag: str                # saklanabilir etiket
    mask: str               # maske metni
    entity: bool
    keyword: bool = False
    checksum: Checksum | None = None

    def found(self, text: str) -> list[str]:
        hits: list[str] = self.regex.findall(text)
        return [m for m in hits if CHECKS[self.checksum](m)] if self.checksum else hits

    def matches(self, text: str) -> list[tuple[tuple[int, int], str]]:
        """(aralık, değer); sağlaması tutmayan eşleşme yok."""
        found = [(m.span(), m.group(1) if self.regex.groups == 1 else m.group(0)) for m in self.regex.finditer(text)]
        return [(span, value) for span, value in found if self.checksum is None or CHECKS[self.checksum](value)]

    def apply(self, text: str, hits: list[str]) -> str:
        if self.checksum:
            for m in hits:
                text = text.replace(m, self.mask)
            return text
        return self.regex.sub(lambda _m: self.mask, text)


def _stages(rules: RuleSet, pack: Pack) -> list[_Stage]:
    enabled: list[tuple[Entity, Action]] = [(e, r.action) for e in pack.entities
                                            if (r := rules.entities.get(e.slug)) is not None and r.enabled]
    stages = [_Stage(re.compile(e.pattern, re.IGNORECASE), a, e.label, e.label,
                     LABEL_FORMAT.format(pattern_name=e.label), True, checksum=e.checksum)
              for e, a in enabled if e.checksum is not None]
    stages += [_Stage(re.compile(e.pattern, re.IGNORECASE), a, e.label, e.label,
                      LABEL_FORMAT.format(pattern_name=e.label.upper()), True)
               for e, a in enabled if e.checksum is None]
    for c in rules.custom:
        if c.kind == "pattern":
            name = pattern_name(c.label)
            stages.append(_Stage(re.compile(template_regex(c.value), re.IGNORECASE), c.action, name, name,
                                 LABEL_FORMAT.format(pattern_name=name.upper()), False))
    # Engel önce: gizleme metni değiştirince engel kelimesini bulamaz (sıralama kararlı, tür içinde sıra korunur)
    keywords = sorted((c for c in rules.custom if c.kind == "keyword"), key=lambda c: c.action != "BLOCK")
    stages += [_Stage(re.compile(keyword_regex(c.value), re.IGNORECASE), c.action, c.value.lower(),
                      pattern_name(c.label), KEYWORD_TAG, False, keyword=True)
               for c in keywords]
    return stages


def evaluate_rules(rules: RuleSet, pack: Pack, text: str, side: str) -> RuleResult:
    """Kural katmanı (maske ve engel). Çıktı tarafında `scan_output` kapalıysa kural uygulanmaz."""
    if side == OUTPUT_SIDE and not rules.scan_output:
        return RuleResult(text, None, ())
    findings: list[RuleFinding] = []
    for stage in _stages(rules, pack):
        hits = stage.found(text)
        if not hits:
            continue
        hit = RuleFinding(stage.label, len(hits), stage.action, stage.tag, stage.entity, stage.keyword)
        if stage.action == "BLOCK":
            return RuleResult(text, hit, (*findings, hit))
        text = stage.apply(text, hits)
        findings.append(hit)
    return RuleResult(text, None, tuple(findings))


def mask_spans(rules: RuleSet, pack: Pack, text: str) -> list[tuple[int, int, str]]:
    """Maskenin ham metindeki aralıkları ve yerine yazılacak etiket (KAY Ş1). `evaluate_rules` ile aynı sıra: önceki
    kuralın bulduğu yer sonrakine kapalı (uzunluğu korunarak boşaltılır), konumlar ham metinde kalır. Eyleme bakılmaz
    (çağıran kuralları MASKE kipinde kurar)."""
    spans: list[tuple[int, int, str]] = []
    for stage in _stages(rules, pack):
        found = [span for span, _ in stage.matches(text)]
        spans += [(start, end, stage.mask) for start, end in found]
        for start, end in found:
            text = text[:start] + HIDDEN * (end - start) + text[end:]
    return spans


def rule_spans(rules: RuleSet, pack: Pack, text: str) -> tuple[tuple[int, int], ...]:
    """Kuralların metinde eşleştiği aralıklar, sıralı (akışta kesim noktası bir eşleşmeyi bölmesin; KS inceleme)."""
    spans: list[tuple[int, int]] = []
    for stage in _stages(rules, pack):
        spans += [span for span, _ in stage.matches(text)]
    return tuple(sorted(spans))
