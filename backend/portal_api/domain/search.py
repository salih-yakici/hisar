from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class SearchHit:
    """Bulunan parça: içerik ve kaynağı (docs/06 › Bağlam derleme biçimi)."""

    content: str
    document_id: UUID
    filename: str
    heading_path: tuple[str, ...]
    page_from: int | None
    page_to: int | None
    score: float
