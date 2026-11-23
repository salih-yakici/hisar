from __future__ import annotations

from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from modules.knowledge.contract import SEARCH_BUCKET, SearchGateway, SearchHit, can_view, require_active, search_groups
from modules.knowledge.ports import KnowledgeScope, RateLimiter, SearchKeys


class CollectionSearchService:
    """`CollectionSearch` sözleşmesinin uygulaması (docs/03): asistanın bu koleksiyondan neyi bulacağını gösterir."""

    def __init__(self, scope: KnowledgeScope, gateway: SearchGateway, limiter: RateLimiter, keys: SearchKeys) -> None:
        self._scope, self._gateway, self._limiter, self._keys = scope, gateway, limiter, keys

    async def search(self, actor: Principal, collection_id: UUID, query: str, top_k: int) -> list[SearchHit]:
        async with self._scope(actor.tenant_id) as uow:
            collection = await uow.collections.get(collection_id)
            if collection is None or not can_view(actor, collection):
                raise AppError("not_found", 404, "Koleksiyon bulunamadı")
            require_active(collection)                              # arşivdeki koleksiyon aranmaz (YT3 K12 b)
            per_minute = (await uow.effective_limits())[Limit.SEARCH_PER_MINUTE]
        if not await self._limiter.hit(SEARCH_BUCKET.key(actor.tenant_id), per_minute, SEARCH_BUCKET.window_s):
            raise AppError("rate_limited", 429, "Dakikalık arama sınırı doldu")
        groups = search_groups(actor, collection)
        return await self._gateway.search([collection.id], query, top_k, await self._keys.key(actor, groups))
