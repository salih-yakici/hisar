"""Değişiklik istekleri (göç 0045, ADR-052): RLS + açık tenant_id (ANAYASA §7.1)."""
from __future__ import annotations

import json
from datetime import datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from hisar_core.errors import AppError
from portal_api.domain.change_requests import ChangeRequest, Proposal

_COLS = ("id, kind, target, target_label, payload, fingerprint, summary, note, requested_by, requester_email, status, "
         "decided_by, decision_note, created_at, decided_at, expires_at")


def _json(v):
    return v if v is None or isinstance(v, dict | list) else json.loads(v)


def _row(r) -> ChangeRequest:
    return ChangeRequest(r.id, r.kind, r.target, r.target_label, _json(r.payload), r.fingerprint,
                         _json(r.summary) or [], r.note, r.requested_by, r.requester_email, r.status, r.decided_by,
                         r.decision_note, r.created_at, r.decided_at, r.expires_at)


class PgChangeRequestRepository:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def _expire(self) -> None:
        """Süresi dolan bekleyenler düşer (ayrı süpürücü yok: okurken)."""
        await self._s.execute(text("""
            UPDATE change_requests SET status = 'expired', decided_at = now()
             WHERE tenant_id = :t AND status = 'pending' AND expires_at < now()"""), {"t": self._t})

    async def create(self, p: Proposal, requested_by: str, requester_email: str | None,
                     expires_at: datetime) -> ChangeRequest:
        await self._expire()
        try:
            async with self._s.begin_nested():
                row = (await self._s.execute(text(f"""
                    INSERT INTO change_requests (tenant_id, kind, target, target_label, payload, fingerprint, summary,
                                                 note, requested_by, requester_email, expires_at)
                    VALUES (:t, :k, :tg, :tl, CAST(:p AS jsonb), :f, CAST(:s AS jsonb), :n, :by, :em, :ex)
                    RETURNING {_COLS}"""),
                    {"t": self._t, "k": p.kind, "tg": p.target[:120], "tl": p.target_label[:200],
                     "p": json.dumps(p.payload, ensure_ascii=False, default=str), "f": p.fingerprint,
                     "s": json.dumps(p.summary, ensure_ascii=False), "n": p.note, "by": requested_by,
                     "em": requester_email, "ex": expires_at})).one()
        except IntegrityError:
            raise AppError("change_request_exists", 409,
                           "Bu hedef için bekleyen bir onay isteği zaten var; önce o sonuçlansın") from None
        return _row(row)

    async def get(self, request_id: UUID) -> ChangeRequest | None:
        await self._expire()
        row = (await self._s.execute(text(f"SELECT {_COLS} FROM change_requests WHERE tenant_id = :t AND id = :i"),
                                     {"t": self._t, "i": request_id})).first()
        return _row(row) if row else None

    async def list(self, pending: bool, limit: int = 100) -> list[ChangeRequest]:
        await self._expire()
        rows = await self._s.execute(text(f"""
            SELECT {_COLS} FROM change_requests
             WHERE tenant_id = :t AND (status = 'pending') = :p ORDER BY created_at DESC LIMIT :n"""),
            {"t": self._t, "p": pending, "n": limit})
        return [_row(r) for r in rows]

    async def decide(self, request_id: UUID, status: str, decided_by: str, note: str | None) -> None:
        await self._s.execute(text("""
            UPDATE change_requests SET status = :s, decided_by = :by, decision_note = :n, decided_at = now()
             WHERE tenant_id = :t AND id = :i AND status = 'pending'"""),
            {"t": self._t, "i": request_id, "s": status, "by": decided_by, "n": note})
