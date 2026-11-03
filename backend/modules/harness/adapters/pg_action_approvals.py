"""İkinci onay bekleyen asistan işlemleri (KK-B, göç 0083): portalın kiracı işleminde `mcp_pending_actions` — RLS +
açık tenant_id (ANAYASA §7.1). Karar (çalıştır / reddet) agent-service'te kalır; burada yalnızca istek ve ikinci onay.
"""
from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from modules.harness.domain.four_eyes import FourEyesAction


class PgActionApprovals:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def get(self, action_id: UUID, *, lock: bool = False) -> FourEyesAction | None:
        row = (await self._s.execute(text(f"""
            SELECT id, user_subject, assistant_slug, connection_slug, tool, arguments, status, expires_at,
                   thread_id, four_eyes, approvers, second_request, second_by, second_at
              FROM mcp_pending_actions WHERE tenant_id = :t AND id = :i{" FOR UPDATE" if lock else ""}"""),
            {"t": self._t, "i": action_id})).first()
        if row is None:
            return None
        return FourEyesAction(row.id, row.user_subject, row.assistant_slug, row.connection_slug, row.tool,
                              dict(row.arguments or {}), row.status, row.expires_at, row.thread_id, row.four_eyes,
                              tuple(row.approvers or ()), row.second_request, row.second_by, row.second_at)

    async def set_request(self, action_id: UUID, request_id: UUID) -> None:
        await self._s.execute(text("""
            UPDATE mcp_pending_actions SET second_request = :r WHERE tenant_id = :t AND id = :i"""),
            {"t": self._t, "i": action_id, "r": request_id})

    async def write_counts(self, start: datetime, end: datetime) -> tuple[dict[str, tuple[int, int]], int]:
        """Değer raporu (KK-C): (asistan → (çalıştırılan, reddedilen) yazma işlemi, görevin onaysız yazması).
        Karar zamanına göre; API'nin otomatik yazması da çalıştırılan sayılır."""
        rows = await self._s.execute(text("""
            SELECT assistant_slug, count(*) FILTER (WHERE status = 'approved') AS approved,
                   count(*) FILTER (WHERE status = 'rejected') AS rejected
              FROM mcp_pending_actions
             WHERE tenant_id = :t AND decided_at >= :s AND decided_at < :e GROUP BY assistant_slug"""),
            {"t": self._t, "s": start, "e": end})
        auto = (await self._s.execute(text("""
            SELECT count(*) FROM task_auto_writes
             WHERE tenant_id = :t AND ok AND created_at >= :s AND created_at < :e"""),
            {"t": self._t, "s": start, "e": end})).scalar_one()
        return {r.assistant_slug: (int(r.approved), int(r.rejected)) for r in rows}, int(auto)

    async def approve_second(self, action_id: UUID, by: str) -> None:
        await self._s.execute(text("""
            UPDATE mcp_pending_actions SET second_by = :b, second_at = now() WHERE tenant_id = :t AND id = :i"""),
            {"t": self._t, "i": action_id, "b": by})
