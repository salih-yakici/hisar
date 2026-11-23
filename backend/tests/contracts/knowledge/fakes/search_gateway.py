"""knowledge sözleşme sahtesi: `FakeSearchGateway` (paket: `tests/contracts/knowledge/fakes/__init__.py`)."""
from __future__ import annotations

from uuid import uuid4

from hisar_core.errors import AppError


class FakeSearchGateway:
    """rag-service yerine: çağrıları kaydeder, sabit bir sonuç döner. Arama metni ve `top_k` rag-service'in uç
    doğrulamasıyla aynı kurala bağlı (`validation_error` 422)."""

    def __init__(self) -> None:
        self.calls: list[dict] = []
        self.down = False

    async def search(self, collection_ids, query, top_k, caller_key, org_token=None):
        from modules.knowledge.contract import SearchHit
        from modules.knowledge.domain.search import clean_query

        if self.down:
            raise AppError("search_unavailable", 502, "kapalı")
        clean_query(query)
        if not 1 <= top_k <= 50:                       # rag-service `SearchIn.top_k`
            raise AppError("validation_error", 422, "top_k 1–50")
        # Kurum ve gruplar istekte yok (SG F0): rag-service anahtardan çözer; testler grubu anahtarın kaydından okur
        self.calls.append({"collection_ids": collection_ids, "query": query, "top_k": top_k, "caller_key": caller_key,
                           "org_token": org_token})
        return [SearchHit("Yıllık izin on dört gündür.", uuid4(), "izin.md", ("İzin", "Madde 3"), 2, 2, 0.0328)]
