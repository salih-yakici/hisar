"""Araç argümanı örüntüleri (ADR-047): değerlendirme beklentisi ve connections kurum kuralı aynı dili kullanır."""
from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Callable
from typing import Any

from hisar_core.errors import AppError

# --- Araç argümanı örüntüleri (ADR-047; M3: hisar_core/patterns.py'den) ----------------------------------------
# Biçimler (değer metne çevrilir; sözlük / liste JSON): `düz metin` değerde geçer (büyük / küçük harf ve boşluk
# farkı yok sayılır), `=metin` birebir eşit, `re:ifade` düzenli ifade (büyük / küçük harf duyarsız). Düzenli ifade
# kullanıcı girdisidir: uzunluk sınırlı, iç içe niceleyici reddedilir, eşlenen değer kısaltılır.

PATTERN_MAX = 200
PATTERN_VALUE_MAX = 4000
# (…+)+, (…*)*, (…+){n} gibi: gruptan sonra niceleyici, grubun içinde de niceleyici
_NESTED = re.compile(r"\((?:[^()\\]|\\.)*[+*}](?:[^()\\]|\\.)*\)\s*[+*{]")


def _pattern_norm(text: str) -> str:
    text = unicodedata.normalize("NFC", text).replace("İ", "i").replace("I", "ı").lower()
    return " ".join(text.split())


def pattern_text(value: object) -> str:
    if isinstance(value, str):
        return value[:PATTERN_VALUE_MAX]
    return json.dumps(value, ensure_ascii=False, sort_keys=True)[:PATTERN_VALUE_MAX]


# DG: argüman tipi — "sayı:" herhangi bir sayı, "sayı:=2" sayı ve 2; sprint kimliği gibi "2" (metin) ↔ 2 (sayı)
# farkını yakalar. Önek kaldırıldıktan sonra kalan, olağan örüntü olarak uygulanır.
TYPE_PREFIXES: dict[str, Callable[[object], bool]] = {
    "sayı:": lambda v: isinstance(v, int | float) and not isinstance(v, bool),
    "metin:": lambda v: isinstance(v, str),
    "dizi:": lambda v: isinstance(v, list),
    "nesne:": lambda v: isinstance(v, dict),
    "mantıksal:": lambda v: isinstance(v, bool),
}


def _type_prefix(pattern: str) -> tuple[Callable[[object], bool] | None, str]:
    for prefix, check in TYPE_PREFIXES.items():
        if pattern.startswith(prefix):
            return check, pattern[len(prefix):].strip()
    return None, pattern


def pattern_check(pattern: str, limit: int = PATTERN_MAX) -> str:
    """Kayıttan önce: biçim ve güvenlik denetimi; temiz örüntü döner."""
    p = str(pattern or "").strip()
    if not p or len(p) > limit:
        raise AppError("validation_error", 422, f"Örüntü 1–{limit} karakter olmalı")
    check, rest = _type_prefix(p)
    if check is not None:
        return p if not rest else p[: len(p) - len(rest)] + pattern_check(rest, limit)
    if p.startswith("re:"):
        body = p[3:]
        if _NESTED.search(body):
            raise AppError("validation_error", 422, f"Örüntü çok karmaşık (iç içe tekrar): {p[:60]}")
        try:
            re.compile(body)
        except re.error:
            raise AppError("validation_error", 422, f"Geçersiz düzenli ifade: {p[:60]}") from None
    return p


def pattern_matches(pattern: str, value: object) -> bool:
    check, rest = _type_prefix(pattern)
    if check is not None:
        return check(value) and (not rest or pattern_matches(rest, value))
    text = pattern_text(value)
    if pattern.startswith("re:"):
        try:
            return re.search(pattern[3:], text, re.IGNORECASE) is not None
        except re.error:
            return False
    if pattern.startswith("="):
        return _pattern_norm(text) == _pattern_norm(pattern[1:])
    return _pattern_norm(pattern) in _pattern_norm(text)


def args_match(expected: dict[str, str] | None, args: dict[str, Any]) -> bool:
    """Her beklenen alan örüntüsü argümanda karşılanır (alan yoksa eşleşmez). Boş beklenti → her argüman."""
    for name, pattern in (expected or {}).items():
        if name not in args or not pattern_matches(pattern, args[name]):
            return False
    return True


def tool_matches(expected: str, step_tool: str) -> bool:
    """Beklenen araç adı ↔ adım adı. Bağlı sistem adımı `mcp:<bağlantı>/<araç>`: araç adı ya da
    `<bağlantı adı>/<araç>` yazılabilir; yerleşik araçlar (search_documents, run_code) adıyla; alt asistan
    adımı `assistant:<kısa ad>` — `ask_assistant` ya da kısa adıyla. Büyük / küçük harf duyarsız."""
    e, s = expected.strip().lower(), step_tool.strip().lower()
    if e == s:
        return True
    if s.startswith("mcp:"):
        tail = s[4:]
        return e == tail.rsplit("/", 1)[-1] or tail.endswith("/" + e) or e == tail
    if s.startswith("assistant:"):
        return e in ("ask_assistant", s, s[len("assistant:"):])
    return False


def step_matches(expected: str, step_tool: str, ancestors: tuple[str, ...] | list[str] = ()) -> bool:
    """Beklenen araç, alt asistan yoluyla (ADR-054): `assistant:<ad>/<araç>` ya da
    `assistant:<a>/assistant:<b>/<araç>` —
    adım o alt asistan(lar)ın içinde olmalı (önekler adımın en yakın üst asistanları). Öneksiz: `tool_matches`."""
    rest = expected.strip()
    chain: list[str] = []
    while rest.lower().startswith("assistant:") and "/" in rest:
        head, rest = rest.split("/", 1)
        chain.append(head.strip().lower())
    if not chain:
        return tool_matches(expected, step_tool)
    tail = [a.strip().lower() for a in ancestors][-len(chain):]
    return tail == chain and tool_matches(rest, step_tool)
