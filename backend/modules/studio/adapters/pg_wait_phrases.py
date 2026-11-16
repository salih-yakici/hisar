"""Bekleme ifadelerinin Postgres uygulaması (göç 0096). Merkezi tablo kiracısız: yazma `hisar_ops` (ops-api), okuma
uygulama rolü; kurum tablosu RLS + açık tenant_id, değişiklik denetim kaydıyla aynı transaction'da (yalnızca tür;
metin denetime yazılmaz). Koşu ve görüşme için kurum başına süreç önbelleği."""
from __future__ import annotations

import time
from datetime import datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from modules.platform.contract import AuditLogFor
from modules.studio.contract import CentralWaitPhrase, WaitPhrase
from modules.studio.domain.wait_phrases import merge
from modules.studio.ports import TenantWaitPhraseStore

_CENTRAL = "SELECT kind, status, phrases, updated_by, updated_at FROM wait_phrases"


def _central(r) -> CentralWaitPhrase:
    return CentralWaitPhrase(r.kind, r.status, tuple(r.phrases), r.updated_by, r.updated_at)


class PgCentralWaitPhrases:
    """Operatör konsolu (`hisar_ops`)."""

    def __init__(self, ops_engine: AsyncEngine) -> None:
        self._engine = ops_engine

    async def list(self) -> list[CentralWaitPhrase]:
        async with self._engine.connect() as conn:
            return [_central(r) for r in await conn.execute(text(_CENTRAL))]

    async def update(self, kind: str, status: str | None, phrases: tuple[str, ...], actor: str) -> CentralWaitPhrase:
        async with self._engine.begin() as conn:
            row = (await conn.execute(text("""
                UPDATE wait_phrases SET status = :s, phrases = :p, updated_by = :by, updated_at = now()
                 WHERE kind = :k RETURNING kind, status, phrases, updated_by, updated_at"""),
                {"k": kind, "s": status, "p": list(phrases), "by": actor})).one_or_none()
        if row is None:
            raise AppError("not_found", 404, "Bekleme ifadesi türü yok")
        return _central(row)


class PgTenantWaitPhrases:
    """Kurum ayarı ve merkezi varsayılanın okunması (uygulama rolü)."""

    def __init__(self, sessions: async_sessionmaker[AsyncSession], audit: AuditLogFor) -> None:
        self._sessions, self._audit = sessions, audit

    async def central(self) -> dict[str, WaitPhrase]:
        async with self._sessions() as s:
            return {r.kind: WaitPhrase(r.kind, r.status, tuple(r.phrases))
                    for r in await s.execute(text("SELECT kind, status, phrases FROM wait_phrases"))}

    async def own(self, tenant_id: UUID) -> dict[str, tuple[str | None, tuple[str, ...] | None, datetime]]:
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = await s.execute(text("""SELECT kind, status, phrases, updated_at FROM tenant_wait_phrases
                                            WHERE tenant_id = :t"""), {"t": tenant_id})
            return {r.kind: (r.status, tuple(r.phrases) if r.phrases else None, r.updated_at) for r in rows}

    async def save(self, tenant_id: UUID, kind: str, status: str | None, phrases: tuple[str, ...] | None,
                   actor: str) -> None:
        async with tenant_session(self._sessions, tenant_id) as s:
            await s.execute(text("""
                INSERT INTO tenant_wait_phrases (tenant_id, kind, status, phrases, updated_by)
                VALUES (:t, :k, :s, :p, :by)
                ON CONFLICT (tenant_id, kind) DO UPDATE SET status = EXCLUDED.status, phrases = EXCLUDED.phrases,
                       updated_by = EXCLUDED.updated_by, updated_at = now()"""),
                {"t": tenant_id, "k": kind, "s": status, "p": list(phrases) if phrases else None, "by": actor})
            await self._audit(s, tenant_id).append("tenant.wait_phrases_changed", resource=kind, actor_type="user",
                                                   detail={"by": actor})

    async def reset(self, tenant_id: UUID, kind: str, actor: str) -> None:
        async with tenant_session(self._sessions, tenant_id) as s:
            gone = (await s.execute(text("""DELETE FROM tenant_wait_phrases WHERE tenant_id = :t AND kind = :k
                                            RETURNING kind"""), {"t": tenant_id, "k": kind})).scalar_one_or_none()
            if gone is not None:
                await self._audit(s, tenant_id).append("tenant.wait_phrases_reset", resource=kind,
                                                       actor_type="user", detail={"by": actor})


class CachedWaitPhrases:
    """Koşu (harness) ve görüşme bileti her istekte veritabanına gitmesin: kurum başına `ttl_s` saniyelik önbellek."""

    def __init__(self, store: TenantWaitPhraseStore, ttl_s: float = 60.0, clock=None) -> None:
        self._store, self._ttl, self._clock = store, ttl_s, clock or time.monotonic
        self._cache: dict[UUID, tuple[float, dict[str, WaitPhrase]]] = {}

    async def effective(self, tenant_id: UUID) -> dict[str, WaitPhrase]:
        now = self._clock()
        hit = self._cache.get(tenant_id)
        if hit and now - hit[0] < self._ttl:
            return hit[1]
        own = {k: (st, ph) for k, (st, ph, _) in (await self._store.own(tenant_id)).items()}
        phrases = merge(await self._store.central(), own)
        self._cache[tenant_id] = (now, phrases)
        return phrases
