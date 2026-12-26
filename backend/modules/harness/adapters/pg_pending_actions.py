"""PendingActions'ın Postgres uygulaması (göç 0032, ADR-040): tenant_session (RLS) + açık tenant_id (ANAYASA §7.1).

Karar satır kilidiyle verilir (aynı işlem iki kez onaylanamaz). Argümanlar karar anında silinir; denetim
kaydına yalnızca bağlantı ve araç adı yazılır (ANAYASA §7.7). Dış çağrı hakkı `started_at`'i tek seferlik doldurur (CY);
çağrının sonucu `outcome`'dadır (CY2, göç 0134).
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
from modules.harness.domain.four_eyes import NETWORK_CODE, ActionStatus, WriteOutcome
from modules.harness.ports import CallStart, PendingAction
from modules.platform.contract import AuditLogFor


def _automatic(alias: str) -> str:
    """Onaysız yazmanın satırı mı (`record_auto`): kararı verilmiş doğar, iki zaman da aynı işlemin `now()`'ı. Kartın
    kararı her zaman ayrı, sonraki bir işlemde yazılır."""
    return f"COALESCE({alias}.created_at = {alias}.decided_at, false)"


_COLUMNS = f"""a.id, a.user_subject, a.assistant_slug, a.connection_slug, a.tool, a.arguments, a.status, a.expires_at,
           a.thread_id, a.four_eyes, a.second_by, a.created_at, a.started_at IS NOT NULL AS started, a.outcome,
           {_automatic("a")} AS automatic"""
_INSERT = text("""
    INSERT INTO mcp_pending_actions (tenant_id, user_subject, assistant_slug, connection_slug, tool, arguments,
                                     expires_at, thread_id, tool_call_id, four_eyes, approvers)
    VALUES (:t, :u, :a, :c, :tool, CAST(:args AS jsonb), :exp, :th, :call, :fe, :ap) RETURNING id, created_at
""")
_LOCK = text(f"SELECT {_COLUMNS} FROM mcp_pending_actions a WHERE a.tenant_id = :t AND a.id = :i FOR UPDATE")
_FIND = text(f"""
    SELECT {_COLUMNS} FROM mcp_pending_actions a
     WHERE a.tenant_id = :t AND a.thread_id = :th AND a.tool_call_id = :call
""")
_DECIDE = text("""
    UPDATE mcp_pending_actions SET status = :s, decided_at = now(), arguments = NULL
     WHERE tenant_id = :t AND id = :i
""")
_START = text("""
    UPDATE mcp_pending_actions SET started_at = now()
     WHERE tenant_id = :t AND id = :i AND status = 'approved' AND started_at IS NULL RETURNING id
""")
_FINISH = text("""
    UPDATE mcp_pending_actions SET outcome = :o, status = :s
     WHERE tenant_id = :t AND id = :i AND started_at IS NOT NULL
       AND (outcome IS NULL OR (outcome = 'no_reply' AND :o <> 'no_reply'))
""")
_INTERRUPT = text("""
    UPDATE mcp_pending_actions SET outcome = 'no_reply', status = 'failed'
     WHERE tenant_id = :t AND thread_id = :th AND status = 'approved' AND started_at >= :since AND outcome IS NULL
""")
_RECORD_AUTO = text("""
    INSERT INTO mcp_pending_actions (tenant_id, user_subject, assistant_slug, connection_slug, tool, arguments, status,
                                     expires_at, decided_at, started_at, thread_id, tool_call_id)
    VALUES (:t, :u, :a, :c, :tool, NULL, 'approved', now(), now(), now(), :th, :call)
    ON CONFLICT (tenant_id, thread_id, tool_call_id) WHERE thread_id IS NOT NULL DO NOTHING RETURNING id
""")
UNKNOWN_BEFORE = text(f"""
    SELECT EXISTS (
        SELECT 1 FROM mcp_pending_actions a
         WHERE a.tenant_id = :t AND a.thread_id = :th AND a.connection_slug = :c AND a.tool = :tool
           AND a.outcome = 'no_reply'
           AND NOT EXISTS (
               SELECT 1 FROM mcp_pending_actions card
                WHERE card.tenant_id = :t AND card.thread_id = :th AND card.connection_slug = :c AND card.tool = :tool
                  AND card.outcome = 'done' AND NOT {_automatic("card")} AND card.decided_at > a.decided_at))
""")


async def interrupt_writes(s: AsyncSession, tenant_id: UUID, thread_id: str, since: datetime) -> None:
    """Koşu kesildi (CY2): thread'de `since`'ten sonra başlamış, sonucu yazılmamış çağrılar "cevap gelmedi" olur. Açık
    oturumda: koşunun durumuyla aynı işlemde. Önceki koşuların ve göçten önceki satırların sonucuna dokunmaz."""
    await s.execute(_INTERRUPT, {"t": tenant_id, "th": thread_id, "since": since})


class PgPendingActions:
    def __init__(self, sessions: async_sessionmaker[AsyncSession], audit: AuditLogFor) -> None:
        self._sessions, self._audit = sessions, audit           # denetim kaydı platform sözleşmesiyle (HS)

    async def propose(self, tenant_id: UUID, user: str, assistant_slug: str, connection_slug: str, tool: str,
                      arguments: dict[str, Any], ttl_s: int, *, thread_id: str | None = None,
                      tool_call_id: str | None = None, four_eyes: bool = False,
                      approvers: tuple[str, ...] = ()) -> PendingAction:
        expires = datetime.now(UTC) + timedelta(seconds=ttl_s)
        async with tenant_session(self._sessions, tenant_id) as s:
            saved = (await s.execute(_INSERT, {
                "t": tenant_id, "u": user, "a": assistant_slug, "c": connection_slug, "tool": tool,
                "args": json.dumps(arguments, ensure_ascii=False), "exp": expires, "th": thread_id,
                "call": tool_call_id, "fe": four_eyes, "ap": list(approvers)})).one()
            await self._audit(s, tenant_id).append("mcp.action_proposed", str(saved.id),
                                                   {**_detail(user, assistant_slug, connection_slug, tool),
                                                    **({"four_eyes": True} if four_eyes else {})}, "user")
        return PendingAction(saved.id, connection_slug, tool, arguments, expires, thread_id, saved.created_at, user,
                             assistant_slug, four_eyes=four_eyes)

    async def find(self, tenant_id: UUID, thread_id: str, tool_call_id: str) -> PendingAction | None:
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(_FIND, {"t": tenant_id, "th": thread_id, "call": tool_call_id})).first()
        return None if row is None else _action(row)

    async def decide(self, tenant_id: UUID, action_id: UUID, user: str, assistant_slug: str,
                     *, approve: bool, again: bool = False, edited: bool = False) -> PendingAction:
        """`edited` (OT O4): kullanıcı argümanı düzenleyip onayladı — denetimde işaretli (argüman yine yazılmaz)."""
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(_LOCK, {"t": tenant_id, "i": action_id})).first()
            if row is None or row.user_subject != user or row.assistant_slug != assistant_slug:
                raise AppError("mcp_action_not_found", 404, "Onay bekleyen işlem bulunamadı")
            if again and (row.status == ("approved" if approve else "rejected")      # kurtarma: karar zaten yazıldı
                          or (approve and row.status == "failed" and row.started)):  # sonucu bilinmeyen çağrı (CY)
                return _action(row)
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
        return _action(row)

    async def failed(self, tenant_id: UUID, action_id: UUID) -> None:
        async with tenant_session(self._sessions, tenant_id) as s:
            await s.execute(text("UPDATE mcp_pending_actions SET status = 'failed' WHERE tenant_id = :t AND id = :i"),
                            {"t": tenant_id, "i": action_id})

    async def finish(self, tenant_id: UUID, action_id: UUID, outcome: WriteOutcome) -> None:
        status = ActionStatus.APPROVED if outcome is WriteOutcome.DONE else ActionStatus.FAILED
        async with tenant_session(self._sessions, tenant_id) as s:
            await s.execute(_FINISH, {"t": tenant_id, "i": action_id, "o": outcome, "s": status})

    async def start(self, tenant_id: UUID, action_id: UUID) -> CallStart:
        async with tenant_session(self._sessions, tenant_id) as s:
            if (await s.execute(_START, {"t": tenant_id, "i": action_id})).first() is not None:
                return CallStart.GRANTED
            row = (await s.execute(_LOCK, {"t": tenant_id, "i": action_id})).first()
        return CallStart.ALREADY if row is not None and row.started else CallStart.REFUSED

    async def record_auto(self, tenant_id: UUID, approver: str, assistant_slug: str, connection_slug: str,
                          tool: str, *, thread_id: str | None = None, tool_call_id: str | None = None) -> CallStart:
        """API `auto` kipi (ADR-046): onaysız çalışan yazma için kayıt — işlem 'approved' + denetim; argümansız."""
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(_RECORD_AUTO, {
                "t": tenant_id, "u": approver[:200], "a": assistant_slug, "c": connection_slug, "tool": tool[:120],
                "th": thread_id if tool_call_id else None, "call": tool_call_id or None})).first()
            if row is None:                                  # aynı çağrının satırı var: ikinci denetim kaydı yok
                found = (await s.execute(_FIND, {"t": tenant_id, "th": thread_id, "call": tool_call_id})).one()
                return CallStart.ALREADY if found.started else CallStart.REFUSED
            action = "sandbox.network_run" if (connection_slug, tool) == NETWORK_CODE else "mcp.auto_write"
            await self._audit(s, tenant_id).append(action, str(row.id),
                                                   _detail(approver, assistant_slug, connection_slug, tool), "user")
        return CallStart.GRANTED

    async def unknown_before(self, tenant_id: UUID, thread_id: str, connection_slug: str, tool: str) -> bool:
        async with tenant_session(self._sessions, tenant_id) as s:
            return bool((await s.execute(UNKNOWN_BEFORE, {"t": tenant_id, "th": thread_id, "c": connection_slug,
                                                           "tool": tool[:120]})).scalar_one())


def _action(row: Any) -> PendingAction:
    return PendingAction(row.id, row.connection_slug, row.tool, dict(row.arguments or {}), row.expires_at,
                         row.thread_id, row.created_at, row.user_subject, row.assistant_slug,
                         ActionStatus(row.status), row.four_eyes, row.started, row.automatic,
                         WriteOutcome(row.outcome) if row.outcome else None)


def _detail(user: str, assistant: str, connection: str, tool: str) -> dict[str, Any]:
    """İçeriksiz: kim, hangi asistan, hangi sistemin hangi aracı. Argüman yok (ANAYASA §7.7)."""
    return {"by": user, "assistant": assistant, "connection": connection, "tool": tool[:120]}
