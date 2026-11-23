"""DocumentSearch'ün rag-service uygulaması: iç ağ, servis belirteci; gömme çağıranın anahtarıyla."""
from __future__ import annotations

from http import HTTPStatus
from uuid import UUID

import httpx

from hisar_core.errors import AppError
from hisar_core.org_token import ORG_TOKEN_HEADER
from hisar_core.service_token import CALLER_KEY_HEADER, SERVICE_TOKEN_HEADER
from modules.harness.domain.caller import CallerKey
from modules.harness.ports import SearchHit


class RagSearch:
    def __init__(self, http: httpx.AsyncClient, base_url: str, token: str, *, timeout_s: float) -> None:
        self._http, self._url, self._token, self._timeout = http, base_url.rstrip("/"), token, timeout_s

    async def search(self, caller: CallerKey, collection_ids: tuple[UUID, ...], query: str,
                     top_k: int) -> list[SearchHit]:
        try:
            r = await self._http.post(
                f"{self._url}/search",
                # Çağıranın anahtarı: sorgu gömmesinin harcaması kiracıya yazılır (ADR-009)
                headers={SERVICE_TOKEN_HEADER: self._token, CALLER_KEY_HEADER: caller.key,
                         **({ORG_TOKEN_HEADER: caller.org_token} if caller.org_token else {})},   # SG F2
                # Kurum ve gruplar rag-service'te anahtardan çözülür (SG F0); gövdede yok
                json={"collection_ids": [str(c) for c in collection_ids], "query": query, "top_k": top_k},
                timeout=self._timeout,
            )
        except httpx.HTTPError as exc:
            raise AppError("search_unavailable", 502, f"Arama servisine ulaşılamadı: {type(exc).__name__}") from None
        if r.status_code >= HTTPStatus.BAD_REQUEST:
            raise AppError("search_unavailable", 502, f"Arama servisi HTTP {r.status_code}")
        return [SearchHit(c["content"], UUID(c["document_id"]), c["filename"], tuple(c["heading_path"]),
                          c["page_from"]) for c in r.json()["chunks"]]
