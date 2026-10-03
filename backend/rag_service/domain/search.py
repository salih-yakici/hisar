"""Arama isteği ve sonucu (docs/03 › rag-service, docs/06 › Arama)."""
from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

from hisar_core.errors import AppError

QUERY_MAX_CHARS = 500
MAX_COLLECTIONS = 20


class RankList(StrEnum):
    VECTOR = "vector"        # pgvector cosine
    TURKISH = "turkish"      # FTS, Snowball kökleyici
    SIMPLE = "simple"        # FTS köksüz: kökleyici kaçırdığında (göç 0010)


ALL_LISTS = (RankList.VECTOR, RankList.TURKISH, RankList.SIMPLE)


@dataclass(frozen=True)
class SearchQuery:
    tenant_id: UUID
    collection_ids: tuple[UUID, ...]
    text: str
    user_groups: tuple[str, ...]
    top_k: int
    lists: tuple[RankList, ...] = ALL_LISTS


@dataclass(frozen=True)
class Hit:
    chunk_id: UUID
    content: str
    document_id: UUID
    filename: str
    heading_path: tuple[str, ...]
    page_from: int | None
    page_to: int | None
    score: float = 0.0


def clean_query(raw: str) -> str:
    text = " ".join(unicodedata.normalize("NFC", raw).split())
    if not text:
        raise AppError("validation_error", 422, "Arama metni boş olamaz")
    if len(text) > QUERY_MAX_CHARS:
        raise AppError("validation_error", 422, f"Arama metni en fazla {QUERY_MAX_CHARS} karakter")
    return text
