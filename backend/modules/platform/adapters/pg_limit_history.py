"""Kurum kısıt değişiklikleri (audit_log `limit.changed`, docs/11): konsolda son değişiklikler."""
from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


class PgLimitHistory:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def recent(self, limit: int) -> list[dict[str, Any]]:
        rows = await self._s.execute(text("""
            SELECT resource AS key, detail, created_at FROM audit_log
             WHERE tenant_id = :t AND action = 'limit.changed' ORDER BY created_at DESC LIMIT :n"""),
            {"t": self._t, "n": limit})
        return [dict(m) for m in rows.mappings()]
