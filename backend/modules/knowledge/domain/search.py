"""Arama isteği ve sonucu (docs/03 › rag-service, docs/06 › Arama)."""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

from hisar_core.text import clean_text

QUERY_MAX_CHARS = 500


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
    return clean_text(raw, QUERY_MAX_CHARS, "Arama metni", min_len=1)
