"""Bağlam bütçesi (ADR-032): modele giden metni sınırlar — KV cache'i dolduran şey saklanan geçmiş değil, o an
işlenen isteklerin bağlam uzunluğudur.

Saf parçalar burada; token sayımı ve kırpma `services/token_budget.py`'de (langchain-core sayıcısı, DZ4 adım 7).
"""
from __future__ import annotations

from typing import Any

SAFETY_TOKENS = 1024          # tahmin hatası + şablon payı
COMPACTED = "(önceki araç sonucu kısaltıldı: bağlam sınırı)"
# `context_too_long` (paylaşılan kod, hisar_core.errors.Shared) iletisi
CONTEXT_TOO_LONG_MESSAGE = "Soru ve gereken bağlam modelin sınırını aşıyor; yeni bir sohbet başlat ya da soruyu kısalt"


def input_budget(context: int, output_cap: int, request_input_cap: int) -> int:
    """Modele giden girdinin üst sınırı: modelin bağlamından çıktı ve güvenlik payı düşülür."""
    return max(0, min(context - output_cap - SAFETY_TOKENS, request_input_cap))


def current_question(messages: list[dict[str, Any]]) -> str:
    """Güncel soru: son asistan / araç iletisinden sonraki kullanıcı iletileri, sırayla birleştirilmiş. Sesli
    görüşmede kullanıcı duraklayıp sürdürünce araya girme yarım cevabı iptal eder ve bağlamda art arda kullanıcı
    iletileri kalır ("Anladım." · "Peki..." · "Sen kimdin?"); yalnızca sonuncusu soru sayılmaz."""
    parts: list[str] = []
    for m in reversed(messages):
        if m.get("role") != "user":
            break
        text = str(m.get("content") or "").strip()
        if text:
            parts.append(text)
    return " ".join(reversed(parts))
