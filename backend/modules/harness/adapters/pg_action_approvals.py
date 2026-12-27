"""İkinci onay bekleyen asistan işlemleri (KK-B, göç 0083): portalın kiracı işleminde `mcp_pending_actions` — RLS +
açık tenant_id (ANAYASA §7.1). Karar (çalıştır / reddet) agent-service'te kalır; burada yalnızca istek ve ikinci onay.
"""
from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from modules.harness.adapters.pg_pending_actions import UNKNOWN_BEFORE
from modules.harness.domain.four_eyes import NETWORK_CODE, FourEyesAction
from modules.harness.domain.tasks import write_digest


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

    async def unknown_before(self, action: FourEyesAction, dedupe_h: int) -> bool:
        lookup = {"t": self._t, "th": action.thread_id, "c": action.connection_slug, "tool": action.tool}
        if (await self._s.execute(UNKNOWN_BEFORE, lookup)).scalar_one():
            return True
        # Görevin onaysız yazması ayrı tabloda, koşu kimliğiyle. Kartını bekleyen koşuda süren yazma yoktur: sonuçsuz
        # satır cevapsızdır
        return bool((await self._s.execute(text("""
            SELECT EXISTS (
                SELECT 1 FROM runs r JOIN task_auto_writes w ON w.tenant_id = r.tenant_id AND w.task_id = r.task_id
                 WHERE r.tenant_id = :t AND coalesce(r.thread_id, r.id)::text = :th AND w.ok IS NULL
                   AND ((w.run_id = r.id AND w.connection = :c AND w.tool = :tool)
                        OR (w.args_hash = :h AND w.created_at >= now() - make_interval(hours => :dh))))"""),
            {**lookup, "h": write_digest(action.connection_slug, action.tool, action.arguments),
             "dh": dedupe_h})).scalar_one())

    async def set_request(self, action_id: UUID, request_id: UUID) -> None:
        await self._s.execute(text("""
            UPDATE mcp_pending_actions SET second_request = :r WHERE tenant_id = :t AND id = :i"""),
            {"t": self._t, "i": action_id, "r": request_id})

    async def write_counts(self, start: datetime, end: datetime) -> tuple[dict[str, tuple[int, int]], int]:
        """Değer raporu (KK-C): (asistan → (çalıştırılan, reddedilen) yazma işlemi, görevin onaysız yazması).
        Karar zamanına göre; API'nin otomatik yazması da çalıştırılan sayılır, ağa çıkan kod sayılmaz (CY2)."""
        rows = await self._s.execute(text("""
            SELECT assistant_slug, count(*) FILTER (WHERE status = 'approved') AS approved,
                   count(*) FILTER (WHERE status = 'rejected') AS rejected
              FROM mcp_pending_actions
             WHERE tenant_id = :t AND decided_at >= :s AND decided_at < :e AND connection_slug <> :code
             GROUP BY assistant_slug"""), {"t": self._t, "s": start, "e": end, "code": NETWORK_CODE[0]})
        auto = (await self._s.execute(text("""
            SELECT count(*) FROM task_auto_writes
             WHERE tenant_id = :t AND ok AND created_at >= :s AND created_at < :e"""),
            {"t": self._t, "s": start, "e": end})).scalar_one()
        return {r.assistant_slug: (int(r.approved), int(r.rejected)) for r in rows}, int(auto)

    async def approve_second(self, action_id: UUID, by: str) -> None:
        await self._s.execute(text("""
            UPDATE mcp_pending_actions SET second_by = :b, second_at = now() WHERE tenant_id = :t AND id = :i"""),
            {"t": self._t, "i": action_id, "b": by})
