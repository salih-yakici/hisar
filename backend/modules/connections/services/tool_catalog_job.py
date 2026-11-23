"""Araç kataloğu gömmesi (ADR-048): portal-api'nin yazdığı araçların açıklamaları sistem anahtarıyla gömülür.

Kiracı kiracı, kendi RLS bağlamında; gömmesi olmayanlar (yeni ya da açıklaması / şeması değişen) parti parti.
Gömme yoksa agent-service aracı yine verir (sıralanamaz); bu iş seçimi mümkün kılar. İçerik loglanmaz.
"""
from __future__ import annotations

import logging

from modules.connections.ports import ToolCatalogScope, ToolEmbedder
from modules.inference.contract import EmbeddingUnavailableError
from modules.platform.contract import TenantDirectory

log = logging.getLogger("hisar.tool_catalog")
BATCH = 32
PER_TENANT = 256          # bir turda kiracı başına en çok (kalan sonraki turda)


class ToolCatalogJob:
    def __init__(self, directory: TenantDirectory, scope: ToolCatalogScope, embedder: ToolEmbedder) -> None:
        self._dir, self._scope, self._embedder = directory, scope, embedder

    async def run(self) -> int:
        done = 0
        for tenant_id in await self._dir.tenant_ids():
            async with self._scope(tenant_id) as jobs:
                pending = await jobs.unembedded_tools(PER_TENANT)
            for i in range(0, len(pending), BATCH):
                part = pending[i:i + BATCH]
                try:
                    vectors = await self._embedder.embed_tools([t for _, _, t in part], tenant_id)
                except EmbeddingUnavailableError:
                    log.warning("tool_catalog.embed_deferred", extra={"tenant_id": str(tenant_id)})
                    break
                async with self._scope(tenant_id) as jobs:
                    await jobs.set_tool_embeddings([(c, n, v) for (c, n, _), v in zip(part, vectors, strict=True)])
                done += len(part)
        if done:
            log.info("tool_catalog.embedded", extra={"tools": done})
        return done
