"""Koruma kurallarının saf ilkeleri (docs/03 › Koruma kuralları, ADR-019, KS): KVKK paketi desenleri, kurumun
kendi kuralı (kelime / kalıp), kalıp → desen, maskeleme etiketi ve sağlama (TCKN, IBAN).

Kural motoru ve LiteLLM'e çeviri bu ilkeleri kullanır; bu dosya yan etkisizdir.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Literal

from hisar_core.errors import AppError

Action = Literal["MASK", "BLOCK"]
RuleKind = Literal["keyword", "pattern"]
Checksum = Literal["tckn", "iban"]
ACTIONS = ("MASK", "BLOCK")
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
