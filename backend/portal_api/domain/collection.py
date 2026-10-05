"""Koleksiyon ve doküman kuralları — saf (docs/03 › Koleksiyonlar ve dokümanlar)."""
from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal, Role
from portal_api.domain.users import normalize_groups

NAME_MAX, DESCRIPTION_MAX, FILENAME_MAX = 80, 500, 200


class DocumentStatus(StrEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"


@dataclass(frozen=True)
class Collection:
    id: UUID
    tenant_id: UUID
    name: str
    description: str | None
    allowed_groups: tuple[str, ...]
    created_at: datetime
    updated_at: datetime
    document_count: int = 0
    ready_count: int = 0
    total_bytes: int = 0
    failed_count: int = 0          # kalıcı hata (taranmış PDF vb.) — "işleniyor" sayılmaz


@dataclass(frozen=True)
class Document:
    id: UUID
    tenant_id: UUID
    collection_id: UUID
    filename: str
    mime_type: str
    object_key: str
    size_bytes: int
    sha256: str
    version: int
    status: DocumentStatus
    error: str | None
    page_count: int | None
    chunk_count: int
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class DocumentSection:
    """Dokümanın indekslenmiş bir parçası (başlık yolu + sayfa + metin), okuma görünümü için."""
    heading_path: tuple[str, ...]
    page_from: int | None
    page_to: int | None
    content: str


@dataclass(frozen=True)
class DocumentContent:
    document: Document
    sections: tuple[DocumentSection, ...]
    truncated: bool


def without_overlap(sections: list[DocumentSection]) -> list[DocumentSection]:
    """Okuma görünümü için parçalar arası örtüşmeyi çıkarır (docs/06: aynı bölümde ~100 token). Parça,
    önceki parçanın sonunu paragraf sınırına kadar tekrar ediyorsa o baş kısım atılır."""
    out: list[DocumentSection] = []
    for s in sections:
        prev = out[-1] if out else None
        content = s.content
        if prev and prev.heading_path == s.heading_path:
            cut = 0
            index = content.find("\n\n")
            while index != -1:
                if prev.content.endswith(content[:index]):
                    cut = index + 2
                index = content.find("\n\n", index + 2)
            content = content[cut:]
        if content.strip():
            out.append(DocumentSection(s.heading_path, s.page_from, s.page_to, content))
    return out


def is_manager(principal: Principal) -> bool:
    return principal.role in (Role.OWNER, Role.ADMIN)


def can_view(principal: Principal, collection: Collection) -> bool:
    """owner/admin hepsini; member yalnızca grupsuz veya grubu kesişen koleksiyonu görür."""
    if is_manager(principal):
        return True
    return not collection.allowed_groups or bool(set(collection.allowed_groups) & set(principal.groups))


def search_groups(principal: Principal, collection: Collection) -> tuple[str, ...]:
    """Aramada rag-service'e giden gruplar. owner/admin koleksiyonun tüm dokümanlarını zaten görür
    (doküman listesi); aramada da aynısını görsün diye koleksiyonun grupları eklenir. member yalnızca kendi
    gruplarıyla arar — asistanın ona vereceği cevabın kaynağı da bu olur."""
    if is_manager(principal):
        return tuple(dict.fromkeys((*principal.groups, *collection.allowed_groups)))
    return principal.groups


def clean_name(raw: str) -> str:
    name = " ".join(unicodedata.normalize("NFC", raw).split())
    if not 1 <= len(name) <= NAME_MAX:
        raise AppError("validation_error", 422, f"Ad 1–{NAME_MAX} karakter olmalı")
    return name


def clean_description(raw: str | None) -> str | None:
    if raw is None:
        return None
    text = unicodedata.normalize("NFC", raw).strip()
    if len(text) > DESCRIPTION_MAX:
        raise AppError("validation_error", 422, f"Açıklama en fazla {DESCRIPTION_MAX} karakter")
    return text or None


def clean_groups(groups: list[str] | tuple[str, ...] | None) -> tuple[str, ...]:
    return normalize_groups(list(groups or []))


def clean_filename(raw: str | None) -> str:
    """Yalnızca görüntü adı (anahtar değil): yol parçaları ve kontrol karakterleri atılır."""
    name = unicodedata.normalize("NFC", (raw or "").replace("\\", "/").rsplit("/", 1)[-1])
    name = "".join(ch for ch in name if unicodedata.category(ch)[0] != "C").strip()
    if not name or name in (".", ".."):
        raise AppError("validation_error", 422, "Dosya adı geçersiz")
    if len(name) > FILENAME_MAX:
        stem, dot, ext = name.rpartition(".")
        name = (stem[: FILENAME_MAX - len(ext) - 1] + dot + ext) if dot else name[:FILENAME_MAX]
    return name
