"""Kurumun webhook'ları ve teslim kaydı (göç 0041): RLS + açık tenant_id (ANAYASA §7.1)."""
from __future__ import annotations

import json
from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.ext.asyncio import AsyncSession

from modules.harness.contract import Delivery, DeliveryStatus, Webhook, WebhookStatus

_COLS = "id, url, events, status, failures, last_status, last_error, last_at, created_at"


def _row(r: Row[Any]) -> Webhook:
    return Webhook(r.id, r.url, tuple(r.events), WebhookStatus(r.status), r.failures, r.last_status, r.last_error,
                   r.last_at, r.created_at)


class PgWebhookRepository:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def list(self) -> list[Webhook]:
        rows = await self._s.execute(text(f"SELECT {_COLS} FROM tenant_webhooks WHERE tenant_id = :t "
                                          "ORDER BY created_at"), {"t": self._t})
        return [_row(r) for r in rows]

    async def get(self, webhook_id: UUID) -> Webhook | None:
        row = (await self._s.execute(text(f"SELECT {_COLS} FROM tenant_webhooks WHERE tenant_id = :t AND id = :i"),
                                     {"t": self._t, "i": webhook_id})).first()
        return _row(row) if row else None

    async def create(self, url: str, events: tuple[str, ...], secret: str, actor: str) -> UUID:
        return (await self._s.execute(text("""
            INSERT INTO tenant_webhooks (tenant_id, url, events, secret, created_by)
            VALUES (:t, :u, :e, :s, :by) RETURNING id"""),
            {"t": self._t, "u": url, "e": list(events), "s": secret, "by": actor})).scalar_one()

    async def delete(self, webhook_id: UUID) -> None:
        await self._s.execute(text("DELETE FROM tenant_webhooks WHERE tenant_id = :t AND id = :i"),
                              {"t": self._t, "i": webhook_id})

    async def set_secret(self, webhook_id: UUID, secret: str) -> None:
        await self._s.execute(text("UPDATE tenant_webhooks SET secret = :s WHERE tenant_id = :t AND id = :i"),
                              {"t": self._t, "i": webhook_id, "s": secret})

    async def activate(self, webhook_id: UUID) -> None:
        await self._s.execute(text("""
            UPDATE tenant_webhooks SET status = 'active', failures = 0 WHERE tenant_id = :t AND id = :i"""),
            {"t": self._t, "i": webhook_id})

    async def add_delivery(self, webhook_id: UUID, event: str, payload: dict[str, Any]) -> UUID:
        return (await self._s.execute(text("""
            INSERT INTO webhook_deliveries (tenant_id, webhook_id, event, payload)
            VALUES (:t, :w, :e, CAST(:p AS jsonb)) RETURNING id"""),
            {"t": self._t, "w": webhook_id, "e": event, "p": json.dumps(payload, ensure_ascii=False)})).scalar_one()

    async def deliveries(self, webhook_id: UUID, limit: int) -> list[Delivery]:
        rows = await self._s.execute(text("""
            SELECT id, event, status, attempts, last_error, created_at, delivered_at FROM webhook_deliveries
             WHERE tenant_id = :t AND webhook_id = :w ORDER BY created_at DESC LIMIT :n"""),
            {"t": self._t, "w": webhook_id, "n": limit})
        return [Delivery(r.id, r.event, DeliveryStatus(r.status), r.attempts, r.last_error, r.created_at,
                         r.delivered_at) for r in rows]
