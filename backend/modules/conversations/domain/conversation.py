"""Portal konuşma geçmişi (ADR-032): kullanıcının asistan / koleksiyon / genel asistan (ADR-037) sohbetleri,
yalnızca kendisi görür.

Modele giden geçmiş en çok son HISTORY_SENT ileti; ince ayarı agent-service'in token bütçesi yapar (ADR-032).
"""
from __future__ import annotations

from hisar_core.errors import AppError
from modules.conversations.contract import MAX_CONTENT, MAX_MESSAGES, ChatMessage, StoredMessage

HISTORY_SENT = MAX_MESSAGES - 1      # + yeni soru = portal sohbet sınırı
CONVERSATION_TITLE_MAX = 80
LIST_LIMIT = 50


def clean_message(text: str) -> str:
    text = (text or "").strip()
    if not text or len(text) > MAX_CONTENT:
        raise AppError("validation_error", 422, f"İleti boş olamaz, en fazla {MAX_CONTENT} karakter")
    return text


def title_of(question: str) -> str:
    line = " ".join(question.split())
    return line if len(line) <= CONVERSATION_TITLE_MAX else line[: CONVERSATION_TITLE_MAX - 1].rstrip() + "…"


def history_for_model(history: list[StoredMessage], question: str) -> list[ChatMessage]:
    """Son HISTORY_SENT ileti + yeni soru. Uzun cevaplar portal ileti sınırına kısaltılır (agent bütçesi
    zaten pencereler); kaynaklar modele gitmez."""
    recent = history[-HISTORY_SENT:]
    return [ChatMessage(m.role, m.content[:MAX_CONTENT]) for m in recent] + [ChatMessage("user", question)]


def sent_seqs(history: list[StoredMessage]) -> list[int]:
    """Modele giden geçmişin ileti sıraları (`history_for_model` ile aynı dilim): özetin kapsadığı son ileti (AM2)."""
    return [m.seq for m in history[-HISTORY_SENT:]]
