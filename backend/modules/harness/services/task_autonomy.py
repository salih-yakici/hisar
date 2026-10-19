"""Kademe 3'e geçiş (OT O3, ADR-075): kapı (kural, ölçüm, kimlik), dört göz isteği (`task_autonomy`), onaylanınca
uygulama ve tetikte yeniden denetim.

İsteği görevin sahibi açar (üye de olabilir, K4); onaylayan ondan farklı bir owner/admin olur (platformun onay
sözleşmesi, ADR-052). Kurumda isteyen dışında yönetici yoksa açılamaz. İstek görevin kapı anındaki hâlini dondurur
(yayındaki sürüm, kurallar, talimat); onay anında değiştiyse istek geçersiz (`change_request_stale`).
"""
from __future__ import annotations

from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal, Role
from modules.harness.domain.autonomy import GateCheck, first_failure, passed
from modules.harness.domain.tasks import AUTONOMOUS
from modules.harness.ports import TaskScope
from modules.harness.services.task_gate import gate_checks
from modules.harness.services.tasks import visible
from modules.platform.contract import ChangeRequest, Proposal, change, digest

KIND = "task_autonomy"


class TaskAutonomyService:
    def __init__(self, scope: TaskScope) -> None:
        self._scope = scope

    async def gate(self, actor: Principal, task_id: UUID) -> tuple[list[GateCheck], UUID | None]:
        """Kapının satırları ve görevin bekleyen kademe 3 isteği (varsa; sahibi geri çekebilir)."""
        async with self._scope(actor.tenant_id) as uow:
            task = visible(actor, await uow.tasks.get(task_id))
            checks = (await gate_checks(uow, task))[0]
            pending = next((r.id for r in await uow.approvals.list(True)
                            if r.kind == KIND and r.target == str(task.id)), None)
        return checks, pending

    async def request(self, actor: Principal, task_id: UUID, note: str | None) -> None:
        """Kapı tutuyorsa dört göz isteği (202, `PendingApproval`); görev kademe 3 olmaz, onay bekler."""
        async with self._scope(actor.tenant_id) as uow:
            task = visible(actor, await uow.tasks.get(task_id))
            if task.owner_subject != actor.subject:
                raise AppError("forbidden", 403, "Kademe 3'ü görevin sahibi ister (görev onun kimliğiyle çalışır)")
            if task.level == AUTONOMOUS:
                raise AppError("validation_error", 422, "Görev zaten kademe 3'te")
            checks, frozen = await gate_checks(uow, task)
            if not passed(checks):
                raise AppError("task_autonomy_gate", 409, first_failure(checks) or "Kapı tutmuyor")
            others = [u for u in await uow.users.list()
                      if u.role in (Role.OWNER, Role.ADMIN) and u.subject != actor.subject]
            if not others:
                raise AppError("four_eyes_needs_two_admins", 409,
                               "Kademe 3 için isteyenden başka bir yönetici onaylamalı; kurumda başka yönetici yok")
            summary = [change("Kademe", "Sahibinin onayıyla yazar", "Kurallara uyanları kendisi yapar")] + [
                change(c.key, "—", c.detail) for c in checks]
            pending = await uow.approvals.propose(actor.subject, Proposal(
                KIND, str(task.id), task.name, {"task_id": str(task.id), **frozen}, digest(frozen), summary,
                (note or "").strip()[:300] or None))
        raise pending

    async def apply(self, actor: Principal, request: ChangeRequest) -> None:
        """Onaylanan istek (ADR-052 applier): hâl değiştiyse ya da kapı artık tutmuyorsa geçersiz."""
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            task = await uow.tasks.get(UUID(request.target))
            if task is None:
                raise AppError("not_found", 404, "Görev bulunamadı")
            checks, frozen = await gate_checks(uow, task)
            if digest(frozen) != request.fingerprint or not passed(checks):
                raise AppError("change_request_stale", 409, "Görev ya da kapı istekten sonra değişti; yeniden iste")
            await uow.tasks.set_level(task.id, AUTONOMOUS)
            await uow.audit.append("task.level_raised", resource=str(task.id), actor_type="user",
                                   detail={"by": actor.subject, "requested_by": request.requested_by})

