"""Konuşma ve sohbet eki saklama (ADR-032, ADR-038, ADR-042), conversations modülünün tabloları.

Zamanlanmış iş (ingest_worker.main), kiracı kiracı ve her biri kendi RLS bağlamında:
- son iletisi kurumun `conversation_retention_days` süresinden eski konuşmalar (iletiler CASCADE); Agent Protocol
  thread'i silinince `conversations.thread_deleted` aynı transaction'da (harness izini temizler, H20 adım 8c);
- konuşmaya hiç bağlanmamış, 24 saati geçmiş ekler;
- süresi dolan ham ekin kaydı boşaltılır (nesneyi sandbox süpürmesi siler).
"""
from __future__ import annotations

import logging
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import timedelta
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.jobs import Events
from hisar_core.limits import Limit
from ingest_worker.ports import TenantDirectory, TenantLimits
from modules.conversations.contract import ThreadDeleted

log = logging.getLogger("hisar.conversations")
PENDING_ATTACHMENT_TTL = timedelta(hours=24)


class PgConversationRetention:
    def __init__(self, session: AsyncSession, tenant_id: UUID, events: Events) -> None:
        self._s, self._t, self._events = session, tenant_id, events

    async def purge_conversations(self, older_than: timedelta) -> int:
        rows = (await self._s.execute(text("""
            DELETE FROM conversations WHERE tenant_id = :t AND updated_at < now() - CAST(:ttl AS interval)
            RETURNING id, owner_key_ref IS NOT NULL AS api"""), {"t": self._t, "ttl": older_than})).all()
        for r in rows:
            if r.api:                                   # Agent Protocol thread'i: durumu harness'te
                await self._events.publish(ThreadDeleted(self._t, r.id))
        return len(rows)

    async def purge_pending_attachments(self, older_than: timedelta) -> int:
        result = await self._s.execute(text("""
            DELETE FROM conversation_attachments
             WHERE tenant_id = :t AND conversation_id IS NULL AND created_at < now() - CAST(:ttl AS interval)"""),
            {"t": self._t, "ttl": older_than})
        return result.rowcount or 0

    async def clear_expired_raw(self) -> int:
        result = await self._s.execute(text("""
            UPDATE conversation_attachments SET raw_key = NULL, raw_expires_at = NULL
             WHERE tenant_id = :t AND raw_expires_at < now()"""), {"t": self._t})
        return result.rowcount or 0


class PgConversationRetentionScope:
    def __init__(self, sessions: async_sessionmaker[AsyncSession], events: Callable[[AsyncSession], Events]) -> None:
        self._sessions, self._events = sessions, events

    @asynccontextmanager
    async def __call__(self, tenant_id: UUID) -> AsyncIterator[PgConversationRetention]:
        async with tenant_session(self._sessions, tenant_id) as s:
            yield PgConversationRetention(s, tenant_id, self._events(s))


class ConversationRetention:
    def __init__(self, directory: TenantDirectory, scope: PgConversationRetentionScope, limits: TenantLimits) -> None:
        self._dir, self._scope, self._limits = directory, scope, limits

    async def run(self) -> int:
        purged = 0
        for tenant_id in await self._dir.tenant_ids():
            try:
                keep = timedelta(days=(await self._limits.effective(tenant_id))[Limit.CONVERSATION_RETENTION_DAYS])
                async with self._scope(tenant_id) as store:
                    purged += await store.purge_conversations(keep)
                    purged += await store.purge_pending_attachments(PENDING_ATTACHMENT_TTL)
                    purged += await store.clear_expired_raw()
            except Exception:  # noqa: BLE001 — bir kiracının hatası diğerlerini durdurmaz
                log.warning("conversations.retention_failed", extra={"tenant_id": str(tenant_id)}, exc_info=True)
        if purged:
            log.info("conversations.retention", extra={"purged": purged})
        return purged
