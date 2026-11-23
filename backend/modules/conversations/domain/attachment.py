"""Sohbete eklenen dosyalar (ADR-038): ham dosya saklanmaz; çıkarılan metin konuşmaya bağlı saklanır, yalnızca
sahibi görür. Konuşmanın bütün ekleri her soruda modele gider (agent-service bağlama sığacak kadar kırpar)."""
from __future__ import annotations

from uuid import UUID

from hisar_core.errors import AppError
from modules.conversations.contract import Attachment

PENDING_TTL_HOURS = 24          # gönderilmemiş (konuşmaya bağlanmamış) ek bu süreden sonra silinir
PARSE_TIMEOUT_S = 60



def unreadable(code: str) -> AppError:
    """Ayrıştırıcı hata kodu → kullanıcıya ne yapacağını söyleyen 422 (kod aynen döner; docs/03). Tanınmayan kod
    `parse_failed`."""
    match code:
        case "scanned_pdf":
            return AppError("scanned_pdf", 422,
                            "Taranmış (görüntü) PDF okunamıyor; metin içeren bir PDF ya da Word dosyası ekle")
        case "encrypted_document":
            return AppError("encrypted_document", 422,
                            "Parola korumalı dosya okunamıyor; korumayı kaldırıp tekrar ekle")
        case "empty_document":
            return AppError("empty_document", 422, "Dosyada okunabilir metin yok")
        case _:
            return AppError("parse_failed", 422, "Dosya okunamadı; bozuk olabilir")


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
