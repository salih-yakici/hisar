"""SearchGateway'in rag-service HTTP uygulaması (iç ağ, servis belirteci; gömme çağıranın anahtarıyla)."""
from __future__ import annotations

from uuid import UUID

import httpx

from hisar_core.errors import AppError
from modules.knowledge.contract import SearchHit


class RagServiceClient:
    def __init__(self, http: httpx.AsyncClient, base_url: str, token: str) -> None:
        self._http, self._url, self._token = http, base_url.rstrip("/"), token

    async def search(self, tenant_id: UUID, collection_ids: list[UUID], query: str, groups: tuple[str, ...],
                     top_k: int, caller_key: str) -> list[SearchHit]:
        try:
            r = await self._http.post(
                f"{self._url}/search",
                # Sorgu gömmesi kurumun anahtarıyla: harcama kurumun takımına (ADR-009, M2 adım 5)
                headers={"x-hisar-service-token": self._token, "x-hisar-caller-key": caller_key},
                json={"tenant_id": str(tenant_id), "collection_ids": [str(c) for c in collection_ids],
                      "query": query, "user_groups": list(groups), "top_k": top_k},
                timeout=30.0,
            )
        except httpx.HTTPError as exc:
            raise AppError("search_unavailable", 502, f"Arama servisine ulaşılamadı: {type(exc).__name__}") from None
        if r.status_code == 422:
            raise AppError("validation_error", 422, "Arama metni geçersiz")
        if r.status_code >= 400:
            # Gömme modeli düştü (embedding_unavailable) dahil: kullanıcıya tek anlam — arama şu an yok
            raise AppError("search_unavailable", 502, f"Arama servisi HTTP {r.status_code}")
        return [SearchHit(c["content"], UUID(c["document_id"]), c["filename"], tuple(c["heading_path"]),
                          c["page_from"], c["page_to"], c["score"]) for c in r.json()["chunks"]]
