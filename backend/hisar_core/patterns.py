"""Araç argümanı örüntüleri (ADR-047): değerlendirme beklentisi ve kayıtlı yanıt eşlemesi — tek yerde.

Örüntü biçimleri (değer metne çevrilir; sözlük / liste JSON olarak):
- `düz metin`  → değerde geçer (büyük / küçük harf ve boşluk farkı yok sayılır)
- `=metin`     → değere birebir eşit (aynı sadeleştirmeyle)
- `re:ifade`   → düzenli ifade, değerde aranır (büyük / küçük harf duyarsız)

Düzenli ifade kullanıcı girdisidir: uzunluk sınırlı, iç içe niceleyici (`(a+)+` gibi felaket geri izleme kalıbı)
reddedilir, eşlenen değer kısaltılır.
"""
from __future__ import annotations

import json
import re
import unicodedata

from hisar_core.errors import AppError

PATTERN_MAX = 200
VALUE_MAX = 4000
# (…+)+, (…*)*, (…+){n} gibi: gruptan sonra niceleyici, grubun içinde de niceleyici
_NESTED = re.compile(r"\((?:[^()\\]|\\.)*[+*}](?:[^()\\]|\\.)*\)\s*[+*{]")


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFC", text).replace("İ", "i").replace("I", "ı").lower()
    return " ".join(text.split())


def as_text(value: object) -> str:
    if isinstance(value, str):
        return value[:VALUE_MAX]
    return json.dumps(value, ensure_ascii=False, sort_keys=True)[:VALUE_MAX]


def check(pattern: str, limit: int = PATTERN_MAX) -> str:
    """Kayıttan önce: biçim ve güvenlik denetimi; temiz örüntü döner."""
    p = str(pattern or "").strip()
    if not p or len(p) > limit:
        raise AppError("validation_error", 422, f"Örüntü 1–{limit} karakter olmalı")
    if p.startswith("re:"):
        body = p[3:]
        if _NESTED.search(body):
            raise AppError("validation_error", 422, f"Örüntü çok karmaşık (iç içe tekrar): {p[:60]}")
        try:
            re.compile(body)
        except re.error:
            raise AppError("validation_error", 422, f"Geçersiz düzenli ifade: {p[:60]}") from None
    return p


def matches(pattern: str, value: object) -> bool:
    text = as_text(value)
    if pattern.startswith("re:"):
        try:
            return re.search(pattern[3:], text, re.IGNORECASE) is not None
        except re.error:
            return False
    if pattern.startswith("="):
        return _norm(text) == _norm(pattern[1:])
    return _norm(pattern) in _norm(text)


def args_match(expected: dict[str, str] | None, args: dict) -> bool:
    """Her beklenen alan örüntüsü argümanda karşılanır (alan yoksa eşleşmez). Boş beklenti → her argüman."""
    for field, pattern in (expected or {}).items():
        if field not in args or not matches(pattern, args[field]):
            return False
    return True


def tool_matches(expected: str, step_tool: str) -> bool:
    """Beklenen araç adı ↔ adım adı. Bağlı sistem adımı `mcp:<bağlantı>/<araç>`: araç adı ya da
    `<bağlantı adı>/<araç>` yazılabilir; yerleşik araçlar (search_documents, kod_calistir) adıyla; alt asistan
    adımı `asistan:<kısa ad>` — `asistana_sor` ya da kısa adıyla. Büyük / küçük harf duyarsız."""
    e, s = expected.strip().lower(), step_tool.strip().lower()
    if e == s:
        return True
    if s.startswith("mcp:"):
        tail = s[4:]
        return e == tail.rsplit("/", 1)[-1] or tail.endswith("/" + e) or e == tail
    if s.startswith("asistan:"):
        return e in ("asistana_sor", s, s[len("asistan:"):])
    return False


def step_matches(expected: str, step_tool: str, ancestors: tuple[str, ...] | list[str] = ()) -> bool:
    """Beklenen araç, alt asistan yoluyla (ADR-054): `asistan:<ad>/<araç>` ya da `asistan:<a>/asistan:<b>/<araç>` —
    adım o alt asistan(lar)ın içinde olmalı (önekler adımın en yakın üst asistanları). Öneksiz: `tool_matches`."""
    rest, chain = expected.strip(), []
    while rest.lower().startswith("asistan:") and "/" in rest:
        head, rest = rest.split("/", 1)
        chain.append(head.strip().lower())
    if not chain:
        return tool_matches(expected, step_tool)
    tail = [a.strip().lower() for a in ancestors][-len(chain):]
    return tail == chain and tool_matches(rest, step_tool)

