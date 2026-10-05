"""QueryEmbedder: sorgu gömmesi, embedding'e kısıtlı sistem anahtarıyla (docs/05)."""
from __future__ import annotations

from uuid import UUID

import httpx

from hisar_core.embeddings import embed


class LiteLLMQueryEmbedder:
    def __init__(self, http: httpx.AsyncClient, key: str, model: str, dimensions: int) -> None:
        self._http, self._key, self._model, self._dims = http, key, model, dimensions

    async def embed_query(self, text: str, tenant_id: UUID) -> list[float]:
        metadata = {"tenant_id": str(tenant_id), "purpose": "search"}
        return (await embed(self._http, self._key, [text], metadata, self._dims, model=self._model))[0]
