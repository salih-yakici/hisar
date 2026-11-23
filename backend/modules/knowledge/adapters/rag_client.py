"""SearchGateway'in rag-service HTTP uygulaması (iç ağ, servis belirteci; gömme çağıranın anahtarıyla). Tek istemci:
portal (koleksiyonda arama) ve agent-service (harness `search_documents`, B3 bağlaması) bunu kullanır."""
from __future__ import annotations

from collections.abc import Sequence
from http import HTTPStatus
from uuid import UUID

import httpx

from hisar_core.errors import AppError
from hisar_core.org_token import ORG_TOKEN_HEADER, org_token_headers
from hisar_core.service_token import CALLER_KEY_HEADER, SERVICE_TOKEN_HEADER
from modules.knowledge.contract import SearchHit


class RagServiceClient:
    def __init__(self, http: httpx.AsyncClient, base_url: str, token: str, *, timeout_s: float) -> None:
        self._http, self._url, self._token, self._timeout = http, base_url.rstrip("/"), token, timeout_s

    async def search(self, collection_ids: Sequence[UUID], query: str, top_k: int, caller_key: str,
                     org_token: str | None = None) -> list[SearchHit]:
        # Kurum ve gruplar belirteçten (SG F2): açıkça verilmişse o (arka plan koşusu), yoksa istek bağlamındaki
        token = {ORG_TOKEN_HEADER: org_token} if org_token else await org_token_headers()
        try:
            r = await self._http.post(
                f"{self._url}/search",
                # Sorgu gömmesi kurumun anahtarıyla: harcama kurumun takımına (ADR-009, M2 adım 5)
                headers={SERVICE_TOKEN_HEADER: self._token, CALLER_KEY_HEADER: caller_key, **token},
                # Kurum ve gruplar rag-service'te anahtardan çözülür (SG F0): anahtar bu grup kümesiyle basılır
                json={"collection_ids": [str(c) for c in collection_ids], "query": query, "top_k": top_k},
                timeout=self._timeout,
            )
        except httpx.HTTPError as exc:
            raise AppError("search_unavailable", 502, f"Arama servisine ulaşılamadı: {type(exc).__name__}") from None
        if r.status_code == HTTPStatus.UNPROCESSABLE_ENTITY:
            raise AppError("validation_error", 422, "Arama metni geçersiz")
        if r.status_code >= HTTPStatus.BAD_REQUEST:
            # Gömme modeli düştü (embedding_unavailable) dahil: kullanıcıya tek anlam — arama şu an yok
            raise AppError("search_unavailable", 502, f"Arama servisi HTTP {r.status_code}")
        return [SearchHit(c["content"], UUID(c["document_id"]), c["filename"], tuple(c["heading_path"]),
                          c["page_from"], c["page_to"], c["score"]) for c in r.json()["chunks"]]
