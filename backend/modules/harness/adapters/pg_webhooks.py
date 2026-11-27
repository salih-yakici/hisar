"""Webhooks portunun Postgres uygulaması (göç 0041): tenant_session (RLS) + açık tenant_id (ANAYASA §7.1)."""
from __future__ import annotations

import json
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.durable import DbosJobs, JobsClient
from hisar_core.jobs import Jobs
from hisar_core.json_values import is_object
from modules.harness.contract import webhook_job
from modules.platform.contract import AuditLogFor

_SUBSCRIBERS = """
    SELECT id FROM tenant_webhooks
     WHERE tenant_id = :t AND status = 'active' AND :e = ANY(events) ORDER BY created_at"""


async def subscriber_ids(s: AsyncSession, tenant_id: UUID, event: str) -> list[UUID]:
    """Olaya abone etkin adresler (oluşturma sırasıyla); açık oturumda."""
    return [r.id for r in await s.execute(text(_SUBSCRIBERS), {"t": tenant_id, "e": event})]


async def lock_subscribers(s: AsyncSession, tenant_id: UUID, event: str) -> list[UUID]:
    """Aynı liste, satırlar transaction sonuna dek silinmeye karşı kilitli (`FOR KEY SHARE`): aynı transaction'da teslim
    kaydı açan olay tüketicisi için (ADR-100) — seçimden sonra silinen adres yabancı anahtar hatasıyla bütün teslimleri
    düşürmesin."""
    return [r.id for r in await s.execute(text(_SUBSCRIBERS + " FOR KEY SHARE"), {"t": tenant_id, "e": event})]


async def insert_delivery(s: AsyncSession, jobs: Jobs, tenant_id: UUID, webhook_id: UUID, event: str,
                          payload: dict[str, Any], source_key: str | None = None) -> UUID | None:
    """Teslim kaydı ve teslim işi açık oturumun transaction'ında (H17). `source_key` verilirse aynı (adres, olay,
    kaynak) ikinci kez yazılmaz → None, iş açılmaz (göç 0113 tekil dizini)."""
    delivery_id = (await s.execute(text("""
        INSERT INTO webhook_deliveries (tenant_id, webhook_id, event, payload, source_key)
        VALUES (:t, :w, :e, CAST(:p AS jsonb), :k)
        ON CONFLICT (tenant_id, webhook_id, event, source_key) WHERE source_key IS NOT NULL DO NOTHING
        RETURNING id"""),
        {"t": tenant_id, "w": webhook_id, "e": event, "p": json.dumps(payload, ensure_ascii=False),
         "k": source_key})).scalar()
    if delivery_id is not None:
        await jobs.enqueue(webhook_job(tenant_id, delivery_id))
    return delivery_id


class PgWebhooks:
    def __init__(self, sessions: async_sessionmaker[AsyncSession], audit: AuditLogFor,
                 jobs: JobsClient | None = None) -> None:
        # jobs: teslim işini kuyruğa koyan istemci (H17); denetim kaydı platform sözleşmesiyle (HS)
        self._sessions, self._audit, self._jobs = sessions, audit, jobs

    async def subscribers(self, tenant_id: UUID, event: str) -> list[UUID]:
        async with tenant_session(self._sessions, tenant_id) as s:
            return await subscriber_ids(s, tenant_id, event)

    async def active_by_url(self, tenant_id: UUID, url: str) -> UUID | None:
        async with tenant_session(self._sessions, tenant_id) as s:
            return (await s.execute(text("""
                SELECT id FROM tenant_webhooks WHERE tenant_id = :t AND url = :u AND status = 'active'
                 ORDER BY created_at LIMIT 1"""), {"t": tenant_id, "u": url})).scalar()

    async def add_delivery(self, tenant_id: UUID, webhook_id: UUID, event: str, payload: dict[str, Any]) -> UUID:
        if self._jobs is None:
            raise RuntimeError("webhook teslim kuyruğu bağlanmadı (PgWebhooks jobs)")
        jobs = self._jobs
        async with tenant_session(self._sessions, tenant_id) as s:
            delivery_id = await insert_delivery(s, DbosJobs(s, jobs), tenant_id, webhook_id, event, payload)
        if delivery_id is None:                      # kaynak anahtarsız kayıt tekil dizine takılmaz
            raise RuntimeError("webhook teslim kaydı açılmadı")
        return delivery_id

    async def delivery(self, tenant_id: UUID, delivery_id: UUID) -> dict[str, Any] | None:
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(text("""
                SELECT d.event, d.payload, d.attempts, d.status, d.webhook_id, w.url, w.secret, w.status AS w_status
                  FROM webhook_deliveries d
                  JOIN tenant_webhooks w ON w.tenant_id = d.tenant_id AND w.id = d.webhook_id
                 WHERE d.tenant_id = :t AND d.id = :id"""), {"t": tenant_id, "id": delivery_id})).first()
        if row is None:
            return None
        payload = row.payload if is_object(row.payload) else json.loads(row.payload)
        return {"event": row.event, "payload": payload, "attempts": row.attempts, "status": row.status,
                "webhook_id": row.webhook_id, "url": row.url, "secret": row.secret, "webhook_status": row.w_status}

    async def record(self, tenant_id: UUID, delivery_id: UUID, *, ok: bool, attempts: int, error: str | None,
                     final: bool, suspend_after: int) -> bool:
        status = "delivered" if ok else ("failed" if final else "pending")
        async with tenant_session(self._sessions, tenant_id) as s:
            webhook_id = (await s.execute(text("""
                UPDATE webhook_deliveries SET status = :st, attempts = :a, last_error = :err,
                       delivered_at = CASE WHEN :ok THEN now() END
                 WHERE tenant_id = :t AND id = :id RETURNING webhook_id"""),
                {"t": tenant_id, "id": delivery_id, "st": status, "a": attempts, "err": error, "ok": ok})).scalar_one()
            if ok or final:
                failures = (await s.execute(text("""
                    UPDATE tenant_webhooks SET failures = CASE WHEN :ok THEN 0 ELSE failures + 1 END,
                           last_status = :st, last_error = :err, last_at = now()
                     WHERE tenant_id = :t AND id = :w RETURNING failures"""),
                    {"t": tenant_id, "w": webhook_id, "ok": ok, "st": status, "err": error})).scalar_one()
                if not ok and failures >= suspend_after:
                    await s.execute(text("""
                        UPDATE tenant_webhooks SET status = 'suspended' WHERE tenant_id = :t AND id = :w"""),
                        {"t": tenant_id, "w": webhook_id})
                    await self._audit(s, tenant_id).append("webhook.suspended", str(webhook_id), {"failures": failures})
                    return True
        return False
