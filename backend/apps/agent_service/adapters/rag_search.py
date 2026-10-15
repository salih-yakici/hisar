"""DocumentSearch'ün rag-service uygulaması: iç ağ, servis belirteci; gömme çağıranın anahtarıyla."""
from __future__ import annotations

from uuid import UUID

import httpx

from apps.agent_service.domain.caller import CallerKey
from apps.agent_service.ports import SearchHit
from hisar_core.errors import AppError


class RagSearch:
    def __init__(self, http: httpx.AsyncClient, base_url: str, token: str) -> None:
        self._http, self._url, self._token = http, base_url.rstrip("/"), token

    async def search(self, caller: CallerKey, collection_ids: tuple[UUID, ...], query: str,
                     top_k: int) -> list[SearchHit]:
        try:
            r = await self._http.post(
                f"{self._url}/search",
                # Çağıranın anahtarı: sorgu gömmesinin harcaması kiracıya yazılır (ADR-009)
                headers={"x-hisar-service-token": self._token, "x-hisar-caller-key": caller.key},
                json={"tenant_id": str(caller.tenant_id), "collection_ids": [str(c) for c in collection_ids],
                      "query": query, "user_groups": list(caller.user_groups), "top_k": top_k},
                timeout=30.0,
            )
        except httpx.HTTPError as exc:
            raise AppError("search_unavailable", 502, f"Arama servisine ulaşılamadı: {type(exc).__name__}") from None
        if r.status_code >= 400:
            raise AppError("search_unavailable", 502, f"Arama servisi HTTP {r.status_code}")
        return [SearchHit(c["content"], UUID(c["document_id"]), c["filename"], tuple(c["heading_path"]),
                          c["page_from"]) for c in r.json()["chunks"]]
