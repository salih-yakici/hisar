"""Portal konuşma geçmişi (ADR-032): kullanıcının asistan / koleksiyon / genel asistan (ADR-037) sohbetleri,
yalnızca kendisi görür.

Modele giden geçmiş en çok son HISTORY_SENT ileti; ince ayarı agent-service'in token bütçesi yapar (ADR-032).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID

from hisar_core.errors import AppError
from portal_api.domain.chat import MAX_CONTENT, MAX_MESSAGES, ChatMessage

HISTORY_SENT = MAX_MESSAGES - 1      # + yeni soru = portal sohbet sınırı
TITLE_MAX = 80
LIST_LIMIT = 50
TARGETS = ("assistant", "collection", "general")


@dataclass(frozen=True)
class Target:
    kind: str                         # assistant | collection | general
    id: UUID | None                   # general'de yok


GENERAL = Target("general", None)


@dataclass(frozen=True)
class Conversation:
    id: UUID
    target: Target
    title: str
    message_count: int
    created_at: datetime
    updated_at: datetime
    target_name: str | None = None    # asistan / koleksiyon adı (liste için); general'de yok


@dataclass(frozen=True)
class StoredMessage:
    seq: int
    role: str
    content: str
    sources: list[dict] = field(default_factory=list)
    created_at: datetime | None = None
    action: dict | None = None        # {"pending": {...}} | {"decision": {"id", "status"}} (ADR-040)
    files: list[dict] = field(default_factory=list)   # teslim edilen dosya kartları (ADR-042); içerik değil


def clean_message(text: str) -> str:
    text = (text or "").strip()
    if not text or len(text) > MAX_CONTENT:
        raise AppError("validation_error", 422, f"İleti boş olamaz, en fazla {MAX_CONTENT} karakter")
    return text


def title_of(question: str) -> str:
    line = " ".join(question.split())
    return line if len(line) <= TITLE_MAX else line[: TITLE_MAX - 1].rstrip() + "…"


def history_for_model(history: list[StoredMessage], question: str) -> list[ChatMessage]:
    """Son HISTORY_SENT ileti + yeni soru. Uzun cevaplar portal ileti sınırına kısaltılır (agent bütçesi
    zaten pencereler); kaynaklar modele gitmez."""
    recent = history[-HISTORY_SENT:]
    return [ChatMessage(m.role, m.content[:MAX_CONTENT]) for m in recent] + [ChatMessage("user", question)]
