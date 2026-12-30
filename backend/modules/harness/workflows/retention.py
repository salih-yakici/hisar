"""harness kayıtlarının saklaması (ADR-031, ADR-042, ADR-044, ADR-046, ADR-048), harness modülünün tabloları.

Zamanlanmış iş (runs-worker), kiracı kiracı ve her biri kendi RLS bağlamında:
- asistan koşu özetleri: ASSISTANT_RUN_RETENTION_DAYS;
- çalıştırma API'si kayıtları: kurumun `api_run_retention_days` kısıtı;
- koşu ayrıntısı: kurumun `run_detail_retention_days` kararı;
- karar verilmemiş kesintili çalıştırmaların checkpoint'leri: 24 saat (onay süresi çoktan geçmiş olur); Agent
  Protocol thread'lerininki (`hisar_thread` işaretli) kalır, thread silinince olayla gider (H20 adım 8c);
- süresi dolan üretilen dosya kayıtları (nesneyi ingest-worker'ın sandbox süpürmesi siler);
- webhook teslim kayıtları: kurumun `webhook_retention_days` kısıtı;
- görev olay gövdeleri (7 gün) ve onaysız yazma kayıtları (8 gün; OT O2–O3).
"""
from __future__ import annotations

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import timedelta
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import affected, tenant_session
from hisar_core.limits import Limit
from modules.harness.ports import TenantLimits
from modules.platform.contract import TenantDirectory

log = logging.getLogger("hisar.harness")
AGENT_CHECKPOINT_TTL = timedelta(hours=24)
TASK_EVENT_TTL = timedelta(days=7)
TASK_AUTO_WRITE_TTL = timedelta(days=8)     # tekrar korumasının en uzun penceresi 168 saat (task_auto_dedupe_h)
_CHECKPOINT_TABLES = ("checkpoint_writes", "checkpoint_blobs", "checkpoints")     # göç 0051, ADR-064


class PgHarnessRetention:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def _delete(self, sql: str, **params: object) -> int:
        return await affected(self._s, text(sql), {"t": self._t, **params})

    async def purge_assistant_runs(self, older_than: timedelta) -> int:
        """Portal / gömme / değerlendirme koşuları (anahtarsız; göç 0055 `runs`)."""
        return await self._delete(
            "DELETE FROM runs WHERE tenant_id = :t AND key_ref IS NULL AND parent_id IS NULL "
            "AND coalesce(started_at, created_at) < now() - CAST(:ttl AS interval)", ttl=older_than)

    async def purge_api_runs(self, older_than: timedelta) -> int:
        """Çalıştırma API'si koşuları ve devamları (kurumun `api_run_retention_days` kısıtı)."""
        return await self._delete(
            "DELETE FROM runs WHERE tenant_id = :t AND (key_ref IS NOT NULL OR parent_id IS NOT NULL) "
            "AND updated_at < now() - CAST(:ttl AS interval)", ttl=older_than)

    async def purge_run_details(self, older_than: timedelta) -> int:
        """Koşu ayrıntısı (KAY; kurumun `run_detail_retention_days` kararı); koşunun özeti kalır."""
        return await self._delete(
            "DELETE FROM run_details WHERE tenant_id = :t AND created_at < now() - CAST(:ttl AS interval)",
            ttl=older_than)

    async def purge_expired_memory(self) -> int:
        """Saklama süresi dolan notlar (AM5; `memory_retention_days` yazılırken konur); görev belleğinde süre yok."""
        return await self._delete("DELETE FROM store WHERE tenant_id = :t AND expires_at < now()")

    async def purge_generated_files(self) -> int:
        return await self._delete("DELETE FROM generated_files WHERE tenant_id = :t AND expires_at < now()")

    async def purge_webhook_deliveries(self, older_than: timedelta) -> int:
        return await self._delete(
            "DELETE FROM webhook_deliveries WHERE tenant_id = :t AND created_at < now() - CAST(:ttl AS interval)",
            ttl=older_than)

    async def purge_task_events(self, older_than: timedelta = TASK_EVENT_TTL) -> int:
        """Gelen olay gövdeleri (OT O2): koşu başladıktan sonra gerekmez; kısa ömürlü."""
        return await self._delete(
            "DELETE FROM task_events WHERE tenant_id = :t AND created_at < now() - CAST(:ttl AS interval)",
            ttl=older_than)

    async def purge_task_auto_writes(self, older_than: timedelta = TASK_AUTO_WRITE_TTL) -> int:
        """Görevin onaysız yazma kayıtları (OT O3): bütçe ve tekrar koruması için; denetim kaydı ayrıca kalır."""
        return await self._delete(
            "DELETE FROM task_auto_writes WHERE tenant_id = :t AND created_at < now() - CAST(:ttl AS interval)",
            ttl=older_than)

    async def purge_agent_checkpoints(self, older_than: timedelta = AGENT_CHECKPOINT_TTL) -> int:
        """En yeni checkpoint'i eski thread'ler tümüyle silinir; bekleyen işlem kaydı denetim için kalır. Agent
        Protocol thread'inin durumu kalıcıdır (thread'in ömrü conversations'ta)."""
        stale = [r.thread_id for r in await self._s.execute(text("""
            SELECT thread_id FROM checkpoints WHERE tenant_id = :t
             GROUP BY thread_id HAVING max(created_at) < now() - CAST(:ttl AS interval)
                AND NOT bool_or(metadata ? 'hisar_thread')"""),
            {"t": self._t, "ttl": older_than})]
        for table in _CHECKPOINT_TABLES:
            await self._s.execute(text(f"DELETE FROM {table} WHERE tenant_id = :t AND thread_id = ANY(:th)"),
                                  {"t": self._t, "th": stale})
        return len(stale)


class PgHarnessRetentionScope:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    @asynccontextmanager
    async def __call__(self, tenant_id: UUID) -> AsyncGenerator[PgHarnessRetention]:
        async with tenant_session(self._sessions, tenant_id) as s:
            yield PgHarnessRetention(s, tenant_id)


class HarnessRetention:
    def __init__(self, sessions: async_sessionmaker[AsyncSession], directory: TenantDirectory, limits: TenantLimits,
                 run_retention_days: int) -> None:
        self._dir, self._scope = directory, PgHarnessRetentionScope(sessions)
        self._limits, self._runs = limits, timedelta(days=run_retention_days)

    async def run(self) -> int:
        purged = 0
        for tenant_id in await self._dir.tenant_ids():
            try:
                api_runs = timedelta(days=await self._limits.get(tenant_id, Limit.API_RUN_RETENTION_DAYS))
                webhooks = timedelta(days=await self._limits.get(tenant_id, Limit.WEBHOOK_RETENTION_DAYS))
                details = timedelta(days=await self._limits.get(tenant_id, Limit.RUN_DETAIL_RETENTION_DAYS))
                async with self._scope(tenant_id) as store:
                    purged += await store.purge_assistant_runs(self._runs)
                    purged += await store.purge_api_runs(api_runs)
                    purged += await store.purge_run_details(details)
                    purged += await store.purge_generated_files()
                    purged += await store.purge_webhook_deliveries(webhooks)
                    purged += await store.purge_task_events()
                    purged += await store.purge_task_auto_writes()
                    purged += await store.purge_agent_checkpoints()
                    purged += await store.purge_expired_memory()
            except Exception:
                log.warning("harness.retention_failed", extra={"tenant_id": str(tenant_id)}, exc_info=True)
        if purged:
            log.info("harness.retention", extra={"purged": purged})
        return purged
