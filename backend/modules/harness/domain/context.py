"""Bağlam bütçesi (ADR-032): modele giden metni sınırlar — KV cache'i dolduran şey saklanan geçmiş değil, o an
işlenen isteklerin bağlam uzunluğudur.

Token sayısı tahmindir (tokenizer çağrısı yok): Türkçe metinde ~3 karakter/token temkinli bir üst tahmin.
Sınırın kesin bekçisi model sunucusudur (vLLM --max-model-len aşılırsa `context_too_long`).
"""
from __future__ import annotations

import json
import math

CHARS_PER_TOKEN = 3
MESSAGE_OVERHEAD = 4          # rol ve ayraç tokenleri
SAFETY_TOKENS = 1024          # tahmin hatası + şablon payı
COMPACTED = "(önceki araç sonucu kısaltıldı: bağlam sınırı)"
# `context_too_long` (paylaşılan kod, hisar_core.errors.Shared) iletisi
CONTEXT_TOO_LONG_MESSAGE = "Soru ve gereken bağlam modelin sınırını aşıyor; yeni bir sohbet başlat ya da soruyu kısalt"


def estimate_tokens(text: str) -> int:
    return math.ceil(len(text) / CHARS_PER_TOKEN)


def message_tokens(message: dict) -> int:
    calls = message.get("tool_calls")
    extra = estimate_tokens(json.dumps(calls, ensure_ascii=False)) if calls else 0
    return MESSAGE_OVERHEAD + estimate_tokens(str(message.get("content") or "")) + extra


def total_tokens(messages: list[dict]) -> int:
    return sum(message_tokens(m) for m in messages)


def input_budget(context: int, output_cap: int, request_input_cap: int) -> int:
    """Modele giden girdinin üst sınırı: modelin bağlamından çıktı ve güvenlik payı düşülür."""
    return max(0, min(context - output_cap - SAFETY_TOKENS, request_input_cap))


def current_question(messages: list[dict]) -> str:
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


def fit_history(messages: list[dict], budget: int) -> tuple[list[dict], int]:
    """Son ileti (kullanıcının sorusu) her zaman kalır; öncekiler yeniden eskiye bütçe dolana kadar eklenir.
    Döner: (kalan iletiler, düşen ileti sayısı)."""
    if not messages:
        return [], 0
    kept, used = [messages[-1]], message_tokens(messages[-1])
    for m in reversed(messages[:-1]):
        cost = message_tokens(m)
        if used + cost > budget:
            break
        kept.append(m)
        used += cost
    kept.reverse()
    return kept, len(messages) - len(kept)


def compact_tool_results(messages: list[dict], budget: int) -> tuple[list[dict], int]:
    """Bütçe aşılırsa en eski araç çıktıları yer tutucuyla değişir (en son araç çıktısı korunur; kaynak
    numaraları ajanın kaynak listesinde kalır). Döner: (iletiler, kısaltılan sayısı)."""
    tool_positions = [i for i, m in enumerate(messages) if m.get("role") == "tool"]
    out, compacted, total = list(messages), 0, total_tokens(messages)
    for i in tool_positions[:-1]:
        if total <= budget:
            break
        if out[i].get("content") == COMPACTED:
            continue
        before = message_tokens(out[i])
        out[i] = {**out[i], "content": COMPACTED}
        total -= before - message_tokens(out[i])
        compacted += 1
    return out, compacted
