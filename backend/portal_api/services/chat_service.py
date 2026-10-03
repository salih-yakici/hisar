from __future__ import annotations

import logging
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from portal_api.domain.chat import PORTAL_ASSISTANT, ChatAnswer, ChatMessage, clean_messages
from portal_api.domain.collection import can_view, search_groups
from portal_api.ports import ApiKeyGateway, AssistantGateway, ChatKeyStore, RateLimiter, TenantScope

log = logging.getLogger("hisar.chat")

CHAT_KEY_TTL_S = 3600            # LiteLLM anahtarının ömrü
CHAT_KEY_CACHE_S = 3300          # Redis'te bundan önce düşer: süresi dolmak üzere anahtar kullanılmaz


class ChatService:
    """Asistana sor (docs/03): koleksiyonda doküman asistanıyla sohbet, harcama kiracıya (ADR-009)."""

    def __init__(self, scope: TenantScope, keys: ApiKeyGateway, assistants: AssistantGateway,
                 key_store: ChatKeyStore, limiter: RateLimiter) -> None:
        self._scope, self._keys, self._assistants = scope, keys, assistants
        self._store, self._limiter = key_store, limiter

    async def ask(self, actor: Principal, collection_id: UUID, messages: list[ChatMessage]) -> ChatAnswer:
        messages = clean_messages(messages)
        async with self._scope(actor.tenant_id) as uow:
            collection = await uow.collections.get(collection_id)
            if collection is None or not can_view(actor, collection):
                raise AppError("not_found", 404, "Koleksiyon bulunamadı")
            per_minute = (await uow.effective_limits())[Limit.AGENT_CALLS_PER_MINUTE]
            tenant, team = await uow.tenants.get(), await uow.tenants.litellm_team()
        if team is None:
            raise AppError("tenant_not_active", 403, "Kurum hesabı henüz hazır değil")
        if not await self._limiter.hit(f"agent:{actor.tenant_id}", per_minute, 60):
            raise AppError("rate_limited", 429, "Dakikalık asistan sınırı doldu")

        groups = search_groups(actor, collection)
        key = await self._key(actor, team, tenant.slug, groups)
        try:
            return await self._assistants.ask(key, PORTAL_ASSISTANT, [collection.id], messages)
        except AppError as exc:
            if exc.code != "invalid_api_key":
                raise
        # Anahtar LiteLLM'de düşmüş (silinmiş/süresi dolmuş): bir kez yenisiyle dene
        await self._store.drop(actor.tenant_id, actor.subject)
        key = await self._key(actor, team, tenant.slug, groups)
        return await self._assistants.ask(key, PORTAL_ASSISTANT, [collection.id], messages)

    async def _key(self, actor: Principal, team: str, slug: str, groups: tuple[str, ...]) -> str:
        """Kullanıcı başına kısa ömürlü anahtar. Gruplar anahtara yazıldığı için grup değişince
        (en geç CHAT_KEY_CACHE_S içinde) yeni anahtar gelir."""
        cached = await self._store.get(actor.tenant_id, actor.subject)
        if cached:
            return cached
        key_id, secret = await self._keys.create_chat_key(team, actor.tenant_id, slug, groups, CHAT_KEY_TTL_S)
        previous = await self._store.put(actor.tenant_id, actor.subject, key_id, secret, CHAT_KEY_CACHE_S)
        if previous and previous != key_id:
            try:
                await self._keys.delete_key(previous)      # süresi dolmuş anahtarlar LiteLLM'de birikmesin
            except AppError:
                log.warning("chat_key.cleanup_deferred")
        return secret
