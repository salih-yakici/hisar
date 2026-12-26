"""Asistan işlemine dört göz (KK-B, owner/admin onaylar): kurum kuralı "İkinci kişi onaylar" dediyse işlemi isteyen
kartından ikinci onaya gönderir (`agent_action` değişiklik isteği, platformun onay sözleşmesi ADR-052); başka bir
yönetici — kural kişi seçtiyse yalnızca onlar — Onay istekleri'nden onaylar. Onay işlemi yürütmez: agent-service'in
kararı ikinci onayı görünce çalıştırır (sohbette isteyen "Çalıştır"a basar; görevde koşu kendiliğinden sürer).

İstek işlemin dondurulmuş hâlini taşır (argümanlar, parmak izi); işlem bu arada sonuçlandıysa ya da süresi dolduysa
istek geçersiz olur. Dört gözlü işlem düzenlenemez (agent-service): onaylanan, çalışanla aynıdır.
"""
from __future__ import annotations

import json
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from modules.harness.domain.four_eyes import (
    KIND,
    REOPENABLE,
    ActionStatus,
    FourEyesAction,
    SecondApproval,
    SecondApprovalState,
    eligible,
)
from modules.harness.ports import TaskScope, TaskUnit
from modules.platform.contract import ChangeRequest, ChangeStatus, Proposal, change, digest

SUMMARY_FIELDS = 12
# Görev koşusu (kanal task) onaylanınca kendiliğinden sürer: (kiracı, sahibi, işlem) → sürdü mü
TaskResume = Callable[[UUID, str, UUID], Awaitable[bool]]


class ActionApprovalsService:
    def __init__(self, scope: TaskScope, resume_task: TaskResume | None = None) -> None:
        self._scope, self._resume_task = scope, resume_task

    async def status(self, actor: Principal, action_id: UUID) -> SecondApproval:
        """İsteyenin kartı: ikinci onayın durumu ve kimlerin onaylayabileceği."""
        async with self._scope(actor.tenant_id) as uow:
            action = _mine(actor, await uow.actions.get(action_id))
            return await _state(uow, action)

    async def request(self, actor: Principal, action_id: UUID, note: str | None) -> SecondApproval:
        """İkinci onaya gönder. Bekleyen istek varsa aynısı döner; kapanmış istekten sonra yeniden gönderilebilir."""
        async with self._scope(actor.tenant_id) as uow:
            action = _mine(actor, await uow.actions.get(action_id, lock=True))
            _open(action)
            current = await _state(uow, action)
            if current.state in ("pending", "approved"):
                return current
            if not current.approvers:
                raise AppError("four_eyes_needs_two_admins", 409,
                               "Bu işlemi onaylayacak başka bir yönetici yok; kurum sahibine kuralı sor")
            connection = next((c for c in await uow.mcp.list() if c.slug == action.connection_slug), None)
            name = connection.name if connection else action.connection_slug
            payload: dict[str, Any] = {"action_id": str(action.id), "assistant": action.assistant_slug,
                       "connection": action.connection_slug, "connection_name": name,
                       "catalog": connection.catalog_slug if connection else None, "tool": action.tool,
                       "arguments": action.arguments}
            if await uow.actions.unknown_before(action, (await uow.effective_limits())[Limit.TASK_AUTO_DEDUPE_H]):
                payload["outcome_unknown_before"] = True         # onaylayan da kartın uyarısını görür (CY2 Y3)
            pending = await uow.approvals.propose(actor.subject, Proposal(
                KIND, str(action.id), f"{name} · {action.tool}", payload, digest(action.arguments),
                _summary(action.arguments), (note or "").strip()[:300] or None))
            await uow.actions.set_request(action.id, pending.request.id)
            await uow.audit.append("mcp.action_second_requested", resource=str(action.id), actor_type="user",
                                   detail={"by": actor.subject, "connection": action.connection_slug,
                                           "tool": action.tool[:120]})
            current = await uow.actions.get(action.id)
            if current is None:
                raise AppError("mcp_action_not_found", 404, "Onay bekleyen işlem bulunamadı")
            return await _state(uow, current)

    async def apply(self, actor: Principal, request: ChangeRequest) -> None:
        """Onaylanan istek (ADR-052 applier): işlem hâlâ bekliyor, argümanlar aynı ve onaylayan uygun olmalı."""
        actor.require(Perm.ACTION_RULES_MANAGE)
        async with self._scope(actor.tenant_id) as uow:
            action = await uow.actions.get(UUID(request.target_ref), lock=True)
            if action is None or action.status != ActionStatus.PENDING or not action.four_eyes \
                    or action.expires_at <= datetime.now(UTC) or digest(action.arguments) != request.fingerprint:
                raise AppError("change_request_stale", 409,
                               "İşlem istekten sonra sonuçlandı ya da süresi doldu; asistandan yeniden istenmeli")
            if not any(a[1] == actor.subject for a in eligible(await uow.approvals.admins(), action.user_subject,
                                                               action.approvers)):
                raise AppError("forbidden", 403, "Bu işlemi kuralda seçilen yöneticiler onaylar")
            current = await uow.approvals.get(request.id, lock=True)
            if current is None or current.status != ChangeStatus.PENDING:       # arada sonuçlandı (G9)
                raise AppError("change_request_closed", 409, "İstek zaten sonuçlanmış")
            await uow.actions.approve_second(action.id, actor.subject)
            await uow.audit.append("mcp.action_second_approved", resource=str(action.id), actor_type="user",
                                   detail={"by": actor.subject, "requested_by": action.user_subject,
                                           "connection": action.connection_slug, "tool": action.tool[:120]})
        if self._resume_task is not None:            # görev koşusuysa sahibi adına sürer (sohbette isteyen basar)
            await self._resume_task(actor.tenant_id, action.user_subject, action.id)


def _mine(actor: Principal, action: FourEyesAction | None) -> FourEyesAction:
    if action is None or action.user_subject != actor.subject or not action.four_eyes:
        raise AppError("mcp_action_not_found", 404, "Onay bekleyen işlem bulunamadı")
    return action


def _open(action: FourEyesAction) -> None:
    if action.status != ActionStatus.PENDING:
        raise AppError("mcp_action_decided", 409, "Bu işlem için zaten karar verildi")
    if action.expires_at <= datetime.now(UTC):
        raise AppError("mcp_action_expired", 410, "İşlemin onay süresi doldu; asistandan yeniden iste")


async def _state(uow: TaskUnit, action: FourEyesAction) -> SecondApproval:
    admins = await uow.approvals.admins()
    emails = {a[1]: a[2] for a in admins}
    who = tuple(a[2] for a in eligible(admins, action.user_subject, action.approvers))
    if action.second_by is not None:
        return SecondApproval(SecondApprovalState.APPROVED, who, action.second_request,
                              emails.get(action.second_by, action.second_by), decided_at=action.second_at)
    if action.status != ActionStatus.PENDING:
        return SecondApproval(SecondApprovalState.CLOSED, who, action.second_request)
    request = await uow.approvals.get(action.second_request) if action.second_request else None
    if request is None:
        return SecondApproval(SecondApprovalState.NONE, who)
    by = emails.get(request.decided_by, request.decided_by) if request.decided_by else None
    shown = request.status in REOPENABLE or request.status == ChangeStatus.PENDING
    state = SecondApprovalState(request.status) if shown else SecondApprovalState.NONE
    return SecondApproval(state, who, request.id, by, request.decision_note, request.decided_at)


def _summary(arguments: dict[str, Any]) -> list[dict[str, Any]]:
    """Onaylayanın tablosu: üst düzey alanlar (iç içe olan kısaltılmış metin); bütünü istekte."""
    out: list[dict[str, Any]] = []
    for key, value in list(arguments.items())[:SUMMARY_FIELDS]:
        shown = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)
        out.append(change(str(key)[:80], "—", shown))
    return out
