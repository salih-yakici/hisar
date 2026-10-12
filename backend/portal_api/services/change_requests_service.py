"""Dört göz (ADR-052, owner/admin): değişiklik isteklerini listele, onayla, reddet, geri çek.

Onay isteği uygulayan servise geri döner (`appliers`): işlem istekteki dondurulmuş hâlle, onaylayanın yetkisiyle
yapılır; denetim kaydında isteyen ve onaylayan birlikte. Hedef istekten sonra değiştiyse istek "stale" olur.
Onaylayan isteyenden farklı olmalı (veritabanında da CHECK). E-posta içeriksiz: işlem türü, hedef adı, bağlantı.
"""
from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal, Role
from portal_api.domain.change_requests import ChangeRequest, clean_decision_note
from portal_api.ports import Notifier, TenantScope

log = logging.getLogger("hisar.change_requests")
KIND_LABELS = {
    "assistant_publish": "Asistan yayını", "assistant_promote": "Üretime alma",
    "mcp_write_tools": "Onaylı yazma aracı", "skill_publish": "Skill yayını", "tool_rules": "Kurum kuralı",
    "publish_rules": "Yayın kuralları",
}
Applier = Callable[[Principal, ChangeRequest], Awaitable[object]]


class ChangeRequestsService:
    def __init__(self, scope: TenantScope, appliers: dict[str, Applier], notifier: Notifier | None = None) -> None:
        self._scope, self._appliers, self._notifier = scope, appliers, notifier

    async def list(self, actor: Principal, pending: bool) -> list[ChangeRequest]:
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            return await uow.change_requests.list(pending)

    async def get(self, actor: Principal, request_id: UUID) -> ChangeRequest:
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            return _found(await uow.change_requests.get(request_id))

    async def approve(self, actor: Principal, request_id: UUID) -> ChangeRequest:
        request = await self._pending(actor, request_id)
        if request.requested_by == actor.subject:
            raise AppError("four_eyes_self", 403, "Kendi isteğini onaylayamazsın; başka bir yönetici onaylamalı")
        try:
            await self._appliers[request.kind](actor, request)
        except AppError as exc:
            if exc.code in ("change_request_stale", "nothing_to_publish", "not_found"):
                await self._decide(actor, request, "stale", exc.message)
            raise
        decided = await self._decide(actor, request, "approved", None)
        await self._tell(request, True, None)
        return decided

    async def reject(self, actor: Principal, request_id: UUID, note: str | None) -> ChangeRequest:
        request = await self._pending(actor, request_id)
        if request.requested_by == actor.subject:
            raise AppError("four_eyes_self", 403, "Kendi isteğini reddetmek yerine geri çek")
        decided = await self._decide(actor, request, "rejected", clean_decision_note(note, required=True))
        await self._tell(request, False, decided.decision_note)
        return decided

    async def withdraw(self, actor: Principal, request_id: UUID) -> ChangeRequest:
        request = await self._pending(actor, request_id)
        if request.requested_by != actor.subject:
            raise AppError("forbidden", 403, "Yalnızca isteyen geri çekebilir")
        return await self._decide(actor, request, "withdrawn", None)

    async def _pending(self, actor: Principal, request_id: UUID) -> ChangeRequest:
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            request = _found(await uow.change_requests.get(request_id))
        if request.status != "pending":
            raise AppError("change_request_closed", 409, f"İstek zaten sonuçlanmış ({request.status})")
        return request

    async def _decide(self, actor: Principal, request: ChangeRequest, status: str, note: str | None) -> ChangeRequest:
        async with self._scope(actor.tenant_id) as uow:
            await uow.change_requests.decide(request.id, status, actor.subject, note)
            await uow.audit.append(f"change.{status}", resource=str(request.id), actor_type="user",
                                   detail={"by": actor.subject, "kind": request.kind,
                                           "requested_by": request.requested_by})
            return _found(await uow.change_requests.get(request.id))

    async def _tell(self, request: ChangeRequest, approved: bool, note: str | None) -> None:
        if self._notifier is None or not request.requester_email:
            return
        try:
            await self._notifier.change_decided(request.requester_email, "", KIND_LABELS[request.kind],
                                                request.target_label, approved, note)
        except Exception:  # noqa: BLE001 — e-posta gitmedi diye karar geri alınmaz
            log.warning("change.notify_failed", exc_info=True)


def _found(request: ChangeRequest | None) -> ChangeRequest:
    if request is None:
        raise AppError("not_found", 404, "İstek bulunamadı")
    return request
