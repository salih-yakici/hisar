"""Dört göz (ADR-052, owner/admin): değişiklik isteklerini listele, onayla, reddet, geri çek — platformun onay
sözleşmesi (`uow.approvals`, HS) üzerinden.

Onay isteği uygulayan servise geri döner (`appliers`): işlem istekteki dondurulmuş hâlle, onaylayanın yetkisiyle
yapılır; denetim kaydında isteyen ve onaylayan birlikte. Hedef istekten sonra değiştiyse istek "stale" olur.
Onaylayan isteyenden farklı olmalı (veritabanında da CHECK). E-posta içeriksiz: işlem türü, hedef adı, bağlantı.
"""
from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.permissions import Perm
from modules.platform.contract import ChangeKind, ChangeRequest, ChangeStatus
from modules.platform.ports import PlatformScope

log = logging.getLogger("hisar.change_requests")
KIND_LABELS = {
    ChangeKind.ASSISTANT_PUBLISH: "Asistan yayını", ChangeKind.ASSISTANT_PROMOTE: "Üretime alma",
    ChangeKind.MCP_WRITE_TOOLS: "Onaylı yazma aracı", ChangeKind.SKILL_PUBLISH: "Skill yayını",
    ChangeKind.TOOL_RULES: "Kurum kuralı", ChangeKind.PUBLISH_RULES: "Yayın kuralları",
    ChangeKind.TASK_AUTONOMY: "Görev kendisi yapsın (kademe 3–4)",
    ChangeKind.AGENT_ACTION: "Asistan işlemi (ikinci onay)",
    ChangeKind.RESOURCE_DELETE: "Kalıcı silme (kaynak yetkisiyle)",
}
Applier = Callable[[Principal, ChangeRequest], Awaitable[object]]


class ChangeRequestsService:
    def __init__(self, scope: PlatformScope, appliers: dict[str, Applier]) -> None:
        self._scope, self._appliers = scope, appliers

    async def list(self, actor: Principal, pending: bool) -> list[ChangeRequest]:  # noqa: FBT001 DZ2 taban (ADR-094)
        actor.require(Perm.APPROVALS_REVIEW)
        async with self._scope(actor.tenant_id) as uow:
            return await uow.approvals.list(pending)

    async def get(self, actor: Principal, request_id: UUID) -> ChangeRequest:
        actor.require(Perm.APPROVALS_REVIEW)
        async with self._scope(actor.tenant_id) as uow:
            return _found(await uow.approvals.get(request_id))

    async def approve(self, actor: Principal, request_id: UUID) -> ChangeRequest:
        request = await self._pending(actor, request_id)
        if request.requested_by == actor.subject:
            raise AppError("four_eyes_self", 403, "Kendi isteğini onaylayamazsın; başka bir yönetici onaylamalı")
        try:
            await self._appliers[request.kind](actor, request)
        except AppError as exc:
            if exc.code in ("change_request_stale", "nothing_to_publish", "not_found", "assistant_not_found"):
                await self._decide(actor, request, ChangeStatus.STALE, exc.message)
            raise
        return await self._decide(actor, request, ChangeStatus.APPROVED, None)

    async def reject(self, actor: Principal, request_id: UUID, note: str | None) -> ChangeRequest:
        request = await self._pending(actor, request_id)
        if request.requested_by == actor.subject:
            raise AppError("four_eyes_self", 403, "Kendi isteğini reddetmek yerine geri çek")
        return await self._decide(actor, request, ChangeStatus.REJECTED, clean_decision_note(note, required=True))

    async def withdraw(self, actor: Principal, request_id: UUID) -> ChangeRequest:
        """İsteyen geri çeker — rolü ne olursa olsun (üye de istek açabilir: görev kademe 3, OT O3). Üye başkasının
        isteğini göremez (404); yönetici görür ama geri çekemez (403)."""
        request = await self._open(actor, request_id)
        if request.requested_by != actor.subject:
            if not actor.can(Perm.APPROVALS_REVIEW):
                raise AppError("not_found", 404, "İstek bulunamadı")
            raise AppError("forbidden", 403, "Yalnızca isteyen geri çekebilir")
        return await self._decide(actor, request, ChangeStatus.WITHDRAWN, None)

    async def _pending(self, actor: Principal, request_id: UUID) -> ChangeRequest:
        actor.require(Perm.APPROVALS_REVIEW)
        return await self._open(actor, request_id)

    async def _open(self, actor: Principal, request_id: UUID) -> ChangeRequest:
        async with self._scope(actor.tenant_id) as uow:
            request = _found(await uow.approvals.get(request_id))
        if request.status != ChangeStatus.PENDING:
            raise AppError("change_request_closed", 409, f"İstek zaten sonuçlanmış ({request.status})")
        return request

    async def _decide(self, actor: Principal, request: ChangeRequest, status: ChangeStatus,
                      note: str | None) -> ChangeRequest:
        async with self._scope(actor.tenant_id) as uow:
            # Denetim kaydı ve isteyene karar e-postası sözleşmenin içinde, kararla aynı transaction'da
            return await uow.approvals.decide(request.id, status, actor.subject, note)


def clean_decision_note(note: str | None, required: bool) -> str | None:  # noqa: FBT001 DZ2 taban (ADR-094)
    value = " ".join((note or "").split())[:500] or None
    if required and not value:
        raise AppError("validation_error", 422, "Ret için gerekçe yaz")
    return value


def _found(request: ChangeRequest | None) -> ChangeRequest:
    if request is None:
        raise AppError("not_found", 404, "İstek bulunamadı")
    return request
