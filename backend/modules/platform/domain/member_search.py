"""Üye ve grup araması (PPY, kişi araması; security §5 şart 2.9): e-postanın yalnızca `@` öncesinde ve grup yolunda
düz metin araması. Joker yok: karşılaştırma `strpos` / `in` ile, `%`, `_` ve `\\` sıradan karakterdir."""
from __future__ import annotations

from collections.abc import Iterable

from hisar_core.resource_access import effective_groups
from modules.platform.contract import MEMBER_QUERY_MIN


def fold(text: str) -> str:
    """Büyük / küçük harf ve ı / i ayrımı olmadan karşılaştırma (SQL eşi: `translate(lower(x), 'ı', 'i')`)."""
    return text.strip().replace("İ", "i").lower().replace("ı", "i")


def person_term(query: str) -> str:
    """Kişide aranan parça: `@` öncesi (tam adres yapıştırılınca kişi bulunur, alan adıyla herkes dökülmez). Alt
    sınırdan kısaysa boş: kişi aranmaz."""
    term = fold(query.split("@", 1)[0])
    return term if len(term) >= MEMBER_QUERY_MIN else ""


def matching_groups(paths: Iterable[str], query: str, limit: int) -> tuple[str, ...]:
    """Üyelerin grup yolları ve üst yollarından arama metnini içerenler, ada göre sıralı."""
    term = fold(query)
    return tuple(p for p in effective_groups(paths) if term in fold(p))[:limit] if term else ()
