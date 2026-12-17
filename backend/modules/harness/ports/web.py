"""harness'ın web araması portları (WA, ADR-107): arama sağlayıcısı, sorgu maskeleyici (guard-service iç ucu) ve
kurumun aylık sayacı. Sorgu ve sonuç loglanmaz; hata türleri sabit kod taşır (`domain/web_search.py`)."""
from datetime import date
from typing import Protocol
from uuid import UUID

from modules.harness.domain.web_search import WebResult


class WebSearch(Protocol):
    async def search(self, query: str, count: int, timeout_s: float) -> list[WebResult]:
        """Sonuçlar (boş olabilir). Yapılamazsa `WebSearchError` (sorgu taşımaz)."""
        ...


class QueryMasker(Protocol):
    async def mask(self, tenant_id: UUID, text: str) -> str:
        """Kurumun koruma kurallarıyla maskelenmiş metin. Yapılamazsa `MaskingError`: arama yapılmaz."""
        ...


class WebSearchUsage(Protocol):
    async def reserve(self, tenant_id: UUID, assistant_slug: str, month: date, monthly_limit: int) -> bool:
        """Kurum kilidiyle bir arama ayırır ve sayar (sağlayıcı sonra hata verse de sayılmış kalır). Kurumun bu ayki
        toplamı sınıra ulaştıysa ayırmaz (False). `monthly_limit` 0 = sınırsız."""
        ...
