"""Konuşma ve sohbet eki saklamasının Postgres deposu (ADR-032, ADR-038, ADR-042): kiracı kiracı, RLS bağlamında.
Agent Protocol thread'i silinince `conversations.thread_deleted` aynı transaction'da (H20 adım 8c). Silinen satırların
resim anahtarları aynı ifadede toplanır (GR): nesneleri çağıran işlem sonrası siler."""
from __future__ import annotations

from collections.abc import AsyncGenerator, Callable
from contextlib import asynccontextmanager
from datetime import timedelta
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import affected, tenant_session
from hisar_core.jobs import Events
from modules.conversations.contract import ThreadDeleted


class PgConversationRetention:
    def __init__(self, session: AsyncSession, tenant_id: UUID, events: Events) -> None:
        self._s, self._t, self._events = session, tenant_id, events
        self._released: list[str] = []

    async def purge_conversations(self, older_than: timedelta) -> int:
        # Ekler CASCADE ile gider; anahtarlar aynı ifadenin anlık görüntüsünden (silinmeyen konuşmanın resmi seçilmez)
        rows = (await self._s.execute(text("""
            WITH gone AS (
              DELETE FROM conversations WHERE tenant_id = :t AND updated_at < now() - CAST(:ttl AS interval)
              RETURNING id, owner_key_ref IS NOT NULL AS api)
            SELECT g.id, g.api, a.image_key FROM gone g
              LEFT JOIN conversation_attachments a
                ON a.tenant_id = :t AND a.conversation_id = g.id AND a.image_key IS NOT NULL"""),
            {"t": self._t, "ttl": older_than})).all()
        gone: dict[UUID, bool] = {}
        for r in rows:
            gone[r.id] = r.api
            if r.image_key:
                self._released.append(r.image_key)
        for conversation_id, api in gone.items():
            if api:                                     # Agent Protocol thread'i: durumu harness'te
                await self._events.publish(ThreadDeleted(self._t, conversation_id))
        return len(gone)

    async def purge_pending_attachments(self, older_than: timedelta) -> int:
        rows = (await self._s.execute(text("""
            DELETE FROM conversation_attachments
             WHERE tenant_id = :t AND conversation_id IS NULL AND created_at < now() - CAST(:ttl AS interval)
            RETURNING image_key"""), {"t": self._t, "ttl": older_than})).all()
        self._released.extend(r.image_key for r in rows if r.image_key)
        return len(rows)

    def released_images(self) -> list[str]:
        return list(self._released)

    async def image_keys(self) -> set[str]:
        return set((await self._s.execute(text("""
            SELECT image_key FROM conversation_attachments WHERE tenant_id = :t AND image_key IS NOT NULL"""),
            {"t": self._t})).scalars())

    async def clear_expired_raw(self) -> int:
        return await affected(self._s, text("""
            UPDATE conversation_attachments SET raw_key = NULL, raw_expires_at = NULL
             WHERE tenant_id = :t AND raw_expires_at < now()"""), {"t": self._t})


class PgConversationRetentionScope:
    def __init__(self, sessions: async_sessionmaker[AsyncSession], events: Callable[[AsyncSession], Events]) -> None:
        self._sessions, self._events = sessions, events

    @asynccontextmanager
    async def __call__(self, tenant_id: UUID) -> AsyncGenerator[PgConversationRetention]:
        async with tenant_session(self._sessions, tenant_id) as s:
            yield PgConversationRetention(s, tenant_id, self._events(s))
