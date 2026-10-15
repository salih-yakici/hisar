"""Sohbete eklenen dosyalar (ADR-038): ham dosya saklanmaz; çıkarılan metin konuşmaya bağlı saklanır, yalnızca
sahibi görür. Konuşmanın bütün ekleri her soruda modele gider (agent-service bağlama sığacak kadar kırpar)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from hisar_core.errors import AppError

PENDING_TTL_HOURS = 24          # gönderilmemiş (konuşmaya bağlanmamış) ek bu süreden sonra silinir
PARSE_TIMEOUT_S = 60

# Ayrıştırıcı hata kodu → kullanıcıya ne yapacağını söyleyen ileti (kod aynen döner; docs/03)
PARSE_ERRORS = {
    "scanned_pdf": "Taranmış (görüntü) PDF okunamıyor; metin içeren bir PDF ya da Word dosyası ekle",
    "encrypted_document": "Parola korumalı dosya okunamıyor; korumayı kaldırıp tekrar ekle",
    "empty_document": "Dosyada okunabilir metin yok",
}


@dataclass(frozen=True)
class Attachment:
    id: UUID
    filename: str
    doc_type: str
    chars: int
    truncated: bool
    content: str
    conversation_id: UUID | None = None
    message_seq: int | None = None
    created_at: datetime | None = None
    raw_key: str | None = None            # kod çalıştırması için saklanan ham dosya (ADR-042), kısa süreli
    raw_expires_at: datetime | None = None


def check_count(ids: list[UUID], per_message: int) -> list[UUID]:
    ids = list(dict.fromkeys(ids))
    if len(ids) > per_message:
        raise AppError("validation_error", 422, f"Bir iletiye en çok {per_message} dosya eklenebilir")
    return ids


def check_budget(existing: list[Attachment], new: list[Attachment], limit: int) -> None:
    if sum(a.chars for a in existing) + sum(a.chars for a in new) > limit:
        raise AppError("attachment_budget_full", 409,
                       "Bu sohbetteki dosyaların toplamı sınırı aşıyor; dosyayı yeni bir sohbette ekle")


def clip(text: str, limit: int) -> tuple[str, bool]:
    """Sınıra kadar; mümkünse paragraf sınırında keser. (metin, kırpıldı mı)."""
    if len(text) <= limit:
        return text, False
    cut = text.rfind("\n\n", 0, limit)
    return text[: cut if cut > limit * 0.8 else limit].rstrip(), True
