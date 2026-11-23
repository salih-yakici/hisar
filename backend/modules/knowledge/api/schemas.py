from uuid import UUID

from pydantic import BaseModel, Field

from modules.knowledge.contract import MAX_COLLECTIONS
from modules.knowledge.domain.search import ALL_LISTS, QUERY_MAX_CHARS, RankList

GROUP_PATTERN = r"^[a-z0-9][a-z0-9_-]{0,40}$"


class SearchIn(BaseModel):
    # Kurum ve gruplar çağıranın anahtarından (SG F0). `tenant_id` yalnızca geçiş için: gönderilirse anahtarınkiyle
    # aynı olmalı; `user_groups` artık okunmaz (bilinmeyen alan yok sayılır).
    tenant_id: UUID | None = None
    collection_ids: list[UUID] = Field(max_length=MAX_COLLECTIONS)
    query: str = Field(max_length=QUERY_MAX_CHARS * 2)        # temizlik sonrası sınır domain'de
    top_k: int = Field(default=8, ge=1, le=50)
    # Ölçüm için (evals/search): hangi listeler birleşsin. Varsayılan üçü.
    lists: list[RankList] = Field(default_factory=lambda: list(ALL_LISTS), min_length=1)


class ChunkOut(BaseModel):
    content: str
    document_id: UUID
    filename: str
    heading_path: list[str]
    page_from: int | None
    page_to: int | None
    score: float


class SearchOut(BaseModel):
    chunks: list[ChunkOut]
