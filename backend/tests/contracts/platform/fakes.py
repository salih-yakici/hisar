"""platform sözleşmesinin sahteleri (ANAYASA §9): sözleşme testi bunları gerçek uygulamayla yan yana koşar; modül
testleri (portal sahte dünyası) aynı sahteyi kullanır."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from hisar_core.errors import AppError
from modules.platform.contract import (
    TTL_DAYS,
    ApprovalRules,
    ChangeRequest,
    Notice,
    PendingApproval,
    Proposal,
    notify_job,
)


class FakeApprovals:
    """`state` kiracılar arası paylaşılır (gerçek tablolar gibi); her örnek tek kiracının kapsamıdır.
    `admins`: kiracının owner/admin'leri → [(kullanıcı kimliği, subject, e-posta)]."""

    def __init__(self, state: dict, tenant_id: UUID, jobs, audit,
                 admins: Callable[[], list[tuple[UUID, str, str]]]) -> None:
        self._state, self._t, self._jobs, self._audit, self._admins = state, tenant_id, jobs, audit, admins
        state.setdefault("rules", {})
        state.setdefault("requests", {})

    async def admins(self) -> list[tuple[UUID, str, str]]:
        return self._admins()

    async def rules(self) -> ApprovalRules:
        return self._state["rules"].get(self._t, ApprovalRules())

    async def save_rules(self, flags: Mapping[str, bool], actor: str) -> ApprovalRules:
        current = await self.rules()
        new = current.flags() | {k: bool(v) for k, v in flags.items() if k in current.flags()}
        if any(new.values()) and not current.any and len(self._admins()) < 2:
            raise AppError("four_eyes_needs_two_admins", 409, "Dört göz için kurumda en az iki yönetici olmalı")
        self._state["rules"][self._t] = ApprovalRules(**new, changed_by=actor, changed_at=datetime.now(UTC))
        return await self.rules()

    async def propose(self, actor: str, proposal: Proposal) -> PendingApproval:
        admins = self._admins()
        if any(r.status == "pending" and (r.kind, r.target) == (proposal.kind, proposal.target)
               for r in self._mine().values()):
            raise AppError("change_request_exists", 409, "Bu hedef için bekleyen bir onay isteği zaten var")
        email = next((e for _, s, e in admins if s == actor), None)
        now = datetime.now(UTC)
        request = ChangeRequest(uuid4(), proposal.kind, proposal.target, proposal.target_label, proposal.payload,
                                proposal.fingerprint, proposal.summary, proposal.note, actor, email, "pending", None,
                                None, now, None, now + timedelta(days=TTL_DAYS))
        self._state["requests"][request.id] = (self._t, request)
        await self._audit.append("change.requested", str(request.id), actor_type="user",
                                 detail={"by": actor, "kind": proposal.kind, "target": proposal.target})
        for user_id, subject, _email in admins:
            if subject != actor:
                await self._jobs.enqueue(notify_job(self._t, Notice.CHANGE_REQUESTED, str(request.id), user_id))
        return PendingApproval(request)

    async def get(self, request_id: UUID) -> ChangeRequest | None:
        return self._mine().get(request_id)

    async def list(self, pending: bool) -> list[ChangeRequest]:
        rows = [r for r in self._mine().values() if (r.status == "pending") == pending]
        return sorted(rows, key=lambda r: r.created_at, reverse=True)

    async def decide(self, request_id: UUID, status: str, decided_by: str, note: str | None) -> ChangeRequest:
        request = self._mine().get(request_id)
        if request is None:
            raise AppError("not_found", 404, "İstek bulunamadı")
        if request.status == "pending":
            self._state["requests"][request_id] = (self._t, replace(
                request, status=status, decided_by=decided_by, decision_note=note, decided_at=datetime.now(UTC)))
        await self._audit.append(f"change.{status}", str(request_id), actor_type="user",
                                 detail={"by": decided_by, "kind": request.kind, "requested_by": request.requested_by})
        if status in ("approved", "rejected") and request.requester_email:
            await self._jobs.enqueue(notify_job(self._t, Notice.CHANGE_DECIDED, str(request_id)))
        return self._mine()[request_id]

    def _mine(self) -> dict[UUID, ChangeRequest]:
        return {i: r for i, (t, r) in self._state["requests"].items() if t == self._t}


class FakeTenantTimezones:
    """`TenantTimezones` (DZ3 A5): kurumun dilimi; ayarlanmamış kurumda kurulum varsayılanı."""

    def __init__(self, zones: Mapping[UUID, str] | None = None) -> None:
        self.zones = dict(zones or {})

    async def timezone(self, tenant_id: UUID) -> str:
        from hisar_core.config import get_settings
        return self.zones.get(tenant_id) or get_settings().default_timezone
