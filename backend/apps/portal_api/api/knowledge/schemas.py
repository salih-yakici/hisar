"""knowledge router'larının şemaları (M6 adım 6; ortak olanlar `apps/portal_api/api/schemas.py`)."""
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from apps.portal_api.api.schemas import OutModel
from modules.knowledge.contract import DocumentStatus

Access = Literal["use", "view", "edit", "delete"]
_GROUPS = Field(default=None, max_length=200)          # kademe başına; sınır resource_groups_max (serviste)


class CollectionOut(OutModel):
    id: UUID
    name: str
    description: str | None
    allowed_groups: list[str]
    access: Access                       # YT3: kişinin kademesi (düğmeler buna göre; rol adına bakılmaz)
    # Yalnızca erişimi değiştirebilene (knowledge.collections.manage); diğerlerine null
    view_groups: list[str] | None = None
    edit_groups: list[str] | None = None
    delete_groups: list[str] | None = None
    document_count: int
    ready_count: int
    failed_count: int
    total_bytes: int
    api_access: bool                     # genel RAG API'si (M2): müşterinin API anahtarı görür
    archived_at: datetime | None = None  # YT3 K12 b: arşivde (aramada / asistanlarda yok; yalnızca düzenleyen görür)
    created_at: datetime
    updated_at: datetime


class CollectionImpactOut(OutModel):
    """Arşivlemeden / kalıcı silmeden önce etki (YT3 K12 b). `searches_30d` tutulmuyor (arama kaydı yok): null."""
    assistants: list[str]
    documents: int
    busy_documents: int                  # alım süren: arşivi ve kalıcı silmeyi engeller
    trashed_documents: int
    searches_30d: int | None


class CollectionCreateIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=500)
    allowed_groups: list[str] = Field(default_factory=list[str], max_length=200)
    view_groups: list[str] | None = _GROUPS
    edit_groups: list[str] | None = _GROUPS
    delete_groups: list[str] | None = _GROUPS
    api_access: bool = False


class CollectionUpdateIn(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=500)
    allowed_groups: list[str] | None = Field(default=None, max_length=200)
    view_groups: list[str] | None = _GROUPS
    edit_groups: list[str] | None = _GROUPS
    delete_groups: list[str] | None = _GROUPS
    api_access: bool | None = None


class SearchIn(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    top_k: int = Field(default=8, ge=1, le=20)


class SearchChunkOut(OutModel):
    content: str
    document_id: UUID
    filename: str
    heading_path: list[str]
    page_from: int | None
    page_to: int | None
    score: float


class SearchOut(OutModel):
    chunks: list[SearchChunkOut]


class DocumentOut(OutModel):
    id: UUID
    collection_id: UUID
    filename: str
    mime_type: str
    size_bytes: int
    version: int
    status: DocumentStatus
    error: str | None      # failed iken doküman hata kodu (docs/03)
    page_count: int | None
    chunk_count: int
    queue_position: int | None
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None = None   # YT3 K12 c: Silinenler'de (geri alınır)


class DocumentSectionOut(OutModel):
    heading_path: list[str]
    page_from: int | None
    page_to: int | None
    content: str


class DocumentContentOut(OutModel):
    document: DocumentOut
    sections: list[DocumentSectionOut]
    truncated: bool         # parça sayısı document_view_max_sections'ı aştı


class DocumentUploadOut(OutModel):
    document: DocumentOut
    replaced: bool
    unchanged: bool


class TrashOut(OutModel):
    """Silinenler: süre (`deleted_retention_days`) dolunca süpürücü kalıcı siler."""
    retention_days: int
    documents: list[DocumentOut]
