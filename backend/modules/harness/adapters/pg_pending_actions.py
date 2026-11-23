"""PendingActions'ın Postgres uygulaması (göç 0032, ADR-040): tenant_session (RLS) + açık tenant_id (ANAYASA §7.1).

Karar satır kilidiyle verilir (aynı işlem iki kez onaylanamaz). Argümanlar karar anında silinir; denetim
kaydına yalnızca bağlantı ve araç adı yazılır (ANAYASA §7.7).
"""
from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from modules.harness.ports import PendingAction
from modules.platform.contract import AuditLogFor

_INSERT = text("""
    INSERT INTO mcp_pending_actions (tenant_id, user_subject, assistant_slug, connection_slug, tool, arguments,
                                     expires_at, thread_id, tool_call_id, four_eyes, approvers)
    VALUES (:t, :u, :a, :c, :tool, CAST(:args AS jsonb), :exp, :th, :call, :fe, :ap) RETURNING id
""")
_LOCK = text("""
    SELECT id, user_subject, assistant_slug, connection_slug, tool, arguments, status, expires_at, thread_id,
           four_eyes, second_by
      FROM mcp_pending_actions WHERE tenant_id = :t AND id = :i FOR UPDATE
""")
_DECIDE = text("""
    UPDATE mcp_pending_actions SET status = :s, decided_at = now(), arguments = NULL
     WHERE tenant_id = :t AND id = :i
""")

class PgPendingActions:
    def __init__(self, sessions: async_sessionmaker[AsyncSession], audit: AuditLogFor) -> None:
        self._sessions, self._audit = sessions, audit           # denetim kaydı platform sözleşmesiyle (HS)

    async def propose(self, tenant_id: UUID, user: str, assistant_slug: str, connection_slug: str, tool: str,
                      arguments: dict[str, Any], ttl_s: int, *, thread_id: str | None = None,
                      tool_call_id: str | None = None, four_eyes: bool = False,
                      approvers: tuple[str, ...] = ()) -> PendingAction:
        expires = datetime.now(UTC) + timedelta(seconds=ttl_s)
        async with tenant_session(self._sessions, tenant_id) as s:
            action_id = (await s.execute(_INSERT, {
                "t": tenant_id, "u": user, "a": assistant_slug, "c": connection_slug, "tool": tool,
                "args": json.dumps(arguments, ensure_ascii=False), "exp": expires, "th": thread_id,
                "call": tool_call_id, "fe": four_eyes, "ap": list(approvers)})).scalar_one()
            await self._audit(s, tenant_id).append("mcp.action_proposed", str(action_id),
                                                   {**_detail(user, assistant_slug, connection_slug, tool),
                                                    **({"four_eyes": True} if four_eyes else {})}, "user")
        return PendingAction(action_id, connection_slug, tool, arguments, expires, thread_id)

    async def find(self, tenant_id: UUID, thread_id: str, tool_call_id: str) -> PendingAction | None:
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(text("""
                SELECT id, connection_slug, tool, arguments, expires_at, thread_id FROM mcp_pending_actions
                 WHERE tenant_id = :t AND thread_id = :th AND tool_call_id = :call"""),
                {"t": tenant_id, "th": thread_id, "call": tool_call_id})).first()
        if row is None:
            return None
        return PendingAction(row.id, row.connection_slug, row.tool, dict(row.arguments or {}), row.expires_at,
                             row.thread_id)

    async def decide(self, tenant_id: UUID, action_id: UUID, user: str, assistant_slug: str,
                     *, approve: bool, again: bool = False, edited: bool = False) -> PendingAction:
        """`edited` (OT O4): kullanıcı argümanı düzenleyip onayladı — denetimde işaretli (argüman yine yazılmaz)."""
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(_LOCK, {"t": tenant_id, "i": action_id})).first()
            if row is None or row.user_subject != user or row.assistant_slug != assistant_slug:
                raise AppError("mcp_action_not_found", 404, "Onay bekleyen işlem bulunamadı")
            if again and row.status == ("approved" if approve else "rejected"):     # kurtarma: karar zaten yazıldı
                return PendingAction(row.id, row.connection_slug, row.tool, dict(row.arguments or {}),
                                     row.expires_at, row.thread_id)
            if row.status != "pending":
                raise AppError("mcp_action_decided", 409, "Bu işlem için zaten karar verildi")
            if row.expires_at <= datetime.now(UTC):
                raise AppError("mcp_action_expired", 410, "İşlemin onay süresi doldu; asistandan yeniden iste")
            if row.four_eyes and approve and edited:
                raise AppError("four_eyes_no_edit", 422,
                               "İkinci onay isteyen işlem düzenlenemez; reddet ve asistandan düzeltilmiş hâlini iste")
            if row.four_eyes and approve and row.second_by is None:
                raise AppError("four_eyes_waiting", 409,
                               "Bu işlem ikinci onay bekliyor; başka bir yönetici onaylayınca çalıştırabilirsin")
            await s.execute(_DECIDE, {"t": tenant_id, "i": action_id, "s": "approved" if approve else "rejected"})
            await self._audit(s, tenant_id).append("mcp.action_approved" if approve else "mcp.action_rejected",
                                                   str(action_id),
                                                   {**_detail(user, assistant_slug, row.connection_slug, row.tool),
                                                    **({"edited": True} if edited else {}),
                                                    **({"second_by": row.second_by} if row.second_by else {})},
                                                   "user")
        return PendingAction(row.id, row.connection_slug, row.tool, dict(row.arguments or {}), row.expires_at,
                             row.thread_id)

    async def failed(self, tenant_id: UUID, action_id: UUID) -> None:
        async with tenant_session(self._sessions, tenant_id) as s:
            await s.execute(text("UPDATE mcp_pending_actions SET status = 'failed' WHERE tenant_id = :t AND id = :i"),
                            {"t": tenant_id, "i": action_id})


    async def record_auto(self, tenant_id: UUID, approver: str, assistant_slug: str, connection_slug: str,
                          tool: str) -> None:
        """API `auto` kipi (ADR-046): onaysız çalışan yazma için kayıt — işlem 'approved' + denetim; argümansız."""
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(text("""
                INSERT INTO mcp_pending_actions (tenant_id, user_subject, assistant_slug, connection_slug, tool,
                                                 arguments, status, expires_at, decided_at)
                VALUES (:t, :u, :a, :c, :tool, NULL, 'approved', now(), now()) RETURNING id"""),
                {"t": tenant_id, "u": approver[:200], "a": assistant_slug, "c": connection_slug,
                 "tool": tool[:120]})).one()
            await self._audit(s, tenant_id).append("mcp.auto_write", str(row.id),
                                                   _detail(approver, assistant_slug, connection_slug, tool), "user")


def _detail(user: str, assistant: str, connection: str, tool: str) -> dict[str, Any]:
    """İçeriksiz: kim, hangi asistan, hangi sistemin hangi aracı. Argüman yok (ANAYASA §7.7)."""
    return {"by": user, "assistant": assistant, "connection": connection, "tool": tool[:120]}
