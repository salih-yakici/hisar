"""Approvals'ın Postgres uygulaması (göç 0045, 0047; ADR-052, HS): `change_requests`, `tenant_approval_rules`,
`users` — RLS + açık tenant_id (ANAYASA §7.1). Çağıranın açık transaction'ında çalışır: istek, denetim kaydı ve
bildirim işleri işlemle birlikte yazılır ya da geri alınır.
"""
from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from hisar_core.errors import AppError
from hisar_core.jobs import Jobs
from hisar_core.json_values import is_array, is_object
from hisar_core.permissions import Perm
from modules.platform.contract import (
    FOUR_EYES_MIN_REVIEWERS,
    TTL_DAYS,
    ApprovalRules,
    AuditLog,
    ChangeKind,
    ChangeRequest,
    ChangeStatus,
    Notice,
    PendingApprovalError,
    Proposal,
    notify_job,
)

_COLS = ("id, kind, target, target_label, payload, fingerprint, summary, note, requested_by, requester_email, status, "
         "decided_by, decision_note, created_at, decided_at, expires_at")
# Onaylayıcılar: onay isteklerini inceleme izni olanlar (etkin izinler, users.permissions — rol adı değil, YT)
_REVIEWER = Perm.APPROVALS_REVIEW.value


def _json(v: Any) -> Any:
    """jsonb sütunu (JSON değeri): sürücü çözdüyse olduğu gibi, metinse çözülür."""
    return v if v is None or is_object(v) or is_array(v) else json.loads(v)


def _row(r: Row[Any]) -> ChangeRequest:
    return ChangeRequest(r.id, ChangeKind(r.kind), r.target, r.target_label, _json(r.payload), r.fingerprint,
                         _json(r.summary) or [], r.note, r.requested_by, r.requester_email, ChangeStatus(r.status),
                         r.decided_by,
                         r.decision_note, r.created_at, r.decided_at, r.expires_at)


class PgApprovals:
    def __init__(self, session: AsyncSession, tenant_id: UUID, jobs: Jobs, audit: AuditLog) -> None:
        self._s, self._t, self._jobs, self._audit = session, tenant_id, jobs, audit

    async def rules(self) -> ApprovalRules:
        row = (await self._s.execute(text(
            "SELECT publish, write, skills, rules, changed_by, changed_at FROM tenant_approval_rules"
            " WHERE tenant_id = :t"), {"t": self._t})).first()
        return ApprovalRules(row.publish, row.write, row.skills, row.rules, row.changed_by, row.changed_at) \
            if row else ApprovalRules()

    async def save_rules(self, flags: Mapping[str, bool], actor: str) -> ApprovalRules:
        current = await self.rules()
        new = current.flags() | {k: bool(v) for k, v in flags.items() if k in current.flags()}
        if any(new.values()) and not current.any and len(await self._admins()) < FOUR_EYES_MIN_REVIEWERS:
            raise AppError("four_eyes_needs_two_admins", 409,
                           "Dört göz için kurumda onay yetkisi olan en az iki kişi olmalı")
        await self._s.execute(text("""
            INSERT INTO tenant_approval_rules (tenant_id, publish, write, skills, rules, changed_by, changed_at)
            VALUES (:t, :publish, :write, :skills, :rules, :by, now())
            ON CONFLICT (tenant_id) DO UPDATE SET publish = EXCLUDED.publish, write = EXCLUDED.write,
              skills = EXCLUDED.skills, rules = EXCLUDED.rules, changed_by = EXCLUDED.changed_by,
              changed_at = now()"""),
            {"t": self._t, "by": actor, **new})
        return await self.rules()

    async def propose(self, actor: str, proposal: Proposal) -> PendingApprovalError:
        admins = await self._admins()
        email = next((a[2] for a in admins if a[1] == actor), None) or await self._email(actor)
        await self._expire()
        try:
            async with self._s.begin_nested():
                row = (await self._s.execute(text(f"""
                    INSERT INTO change_requests (tenant_id, kind, target, target_label, payload, fingerprint, summary,
                                                 note, requested_by, requester_email, expires_at)
                    VALUES (:t, :k, :tg, :tl, CAST(:p AS jsonb), :f, CAST(:s AS jsonb), :n, :by, :em, :ex)
                    RETURNING {_COLS}"""),
                    {"t": self._t, "k": proposal.kind, "tg": proposal.target_ref[:120],
                     "tl": proposal.target_label[:200],
                     "p": json.dumps(proposal.payload, ensure_ascii=False, default=str), "f": proposal.fingerprint,
                     "s": json.dumps(proposal.summary, ensure_ascii=False), "n": proposal.note, "by": actor,
                     "em": email, "ex": datetime.now(UTC) + timedelta(days=TTL_DAYS)})).one()
        except IntegrityError as exc:
            # Yalnızca "aynı hedefte bekleyen istek" (tekil dizin); başka bütünlük hatası (ör. tür kısıtı) gizlenmez
            if getattr(getattr(exc.orig, "diag", None), "constraint_name", None) != "change_requests_one_pending":
                raise
            raise AppError("change_request_exists", 409,
                           "Bu hedef için bekleyen bir onay isteği zaten var; önce o sonuçlansın") from None
        request = _row(row)
        await self._audit.append("change.requested", str(request.id), actor_type="user",
                                 detail={"by": actor, "kind": proposal.kind, "target": proposal.target_ref})
        for user_id, subject, _email in admins:           # diğer yöneticilere içeriksiz e-posta
            if subject != actor:
                await self._jobs.enqueue(notify_job(self._t, Notice.CHANGE_REQUESTED, str(request.id), user_id))
        return PendingApprovalError(request)

    async def get(self, request_id: UUID, *, lock: bool = False) -> ChangeRequest | None:
        await self._expire()
        row = (await self._s.execute(text(f"""
            SELECT {_COLS} FROM change_requests WHERE tenant_id = :t AND id = :i{" FOR UPDATE" if lock else ""}"""),
            {"t": self._t, "i": request_id})).first()
        return _row(row) if row else None

    async def list(self, *, pending: bool, limit: int = 100) -> list[ChangeRequest]:
        await self._expire()
        rows = await self._s.execute(text(f"""
            SELECT {_COLS} FROM change_requests
             WHERE tenant_id = :t AND (status = 'pending') = :p ORDER BY created_at DESC LIMIT :n"""),
            {"t": self._t, "p": pending, "n": limit})
        return [_row(r) for r in rows]

    async def decide(self, request_id: UUID, status: ChangeStatus, decided_by: str, note: str | None) -> ChangeRequest:
        request = await self.get(request_id, lock=True)
        if request is None:
            raise AppError("not_found", 404, "İstek bulunamadı")
        if request.status != ChangeStatus.PENDING:
            raise AppError("change_request_closed", 409, f"İstek zaten sonuçlanmış ({request.status})")
        await self._s.execute(text("""
            UPDATE change_requests SET status = :s, decided_by = :by, decision_note = :n, decided_at = now()
             WHERE tenant_id = :t AND id = :i AND status = 'pending'"""),
            {"t": self._t, "i": request_id, "s": status, "by": decided_by, "n": note})
        await self._audit.append(f"change.{status}", str(request_id), actor_type="user",
                                 detail={"by": decided_by, "kind": request.kind, "requested_by": request.requested_by})
        if status in (ChangeStatus.APPROVED, ChangeStatus.REJECTED) and request.requester_email:
            # İsteyene karar e-postası kararla aynı transaction'da kuyrukta (H17); gitmedi diye karar geri alınmaz
            await self._jobs.enqueue(notify_job(self._t, Notice.CHANGE_DECIDED, str(request_id)))
        decided = await self.get(request_id)
        assert decided is not None
        return decided

    async def _expire(self) -> None:
        """Süresi dolan bekleyenler düşer (ayrı süpürücü yok: okurken)."""
        await self._s.execute(text("""
            UPDATE change_requests SET status = 'expired', decided_at = now()
             WHERE tenant_id = :t AND status = 'pending' AND expires_at < now()"""), {"t": self._t})

    async def admins(self) -> list[tuple[UUID, str, str]]:
        return await self._admins()

    async def _admins(self) -> list[tuple[UUID, str, str]]:
        rows = await self._s.execute(text(
            "SELECT id, idp_subject, email FROM users WHERE tenant_id = :t AND :p = ANY(permissions)"),
            {"t": self._t, "p": _REVIEWER})
        return [(r.id, r.idp_subject, r.email) for r in rows]

    async def _email(self, subject: str) -> str | None:
        return (await self._s.execute(text(
            "SELECT email FROM users WHERE tenant_id = :t AND idp_subject = :s"), {"t": self._t, "s": subject})
        ).scalar()
