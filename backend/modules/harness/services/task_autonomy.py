"""Kademe 3–4'e geçiş (OT O3–O4, ADR-075/076): kapı, dört göz isteği (`task_autonomy`), onaylanınca uygulama; kurumun
tam otonomi ayarı ve "tam otonomiyi durdur".

İsteği görevin sahibi açar (üye de olabilir, K4); onaylayan ondan farklı bir owner/admin olur (platformun onay
sözleşmesi, ADR-052). Kurumda isteyen dışında yönetici yoksa açılamaz. İstek görevin kapı anındaki hâlini dondurur
(yayındaki sürüm, kurallar, talimat); onay anında değiştiyse istek geçersiz (`change_request_stale`).
Kademe 4: görev kademe 3'te olmalı, onaylayan başka bir **owner** (kademe 3'te admin yeterli); kurum ayarı yalnızca
owner'ın, kapatılınca kademe 4 görevler 3'e iner.
"""
from __future__ import annotations

from typing import Literal
from uuid import UUID

from hisar_core import metrics
from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from modules.harness.domain.autonomy import GateCheck, first_failure, passed
from modules.harness.domain.tasks import AUTONOMOUS, FULL
from modules.harness.ports import TaskScope, TaskUnit
from modules.harness.services.task_gate import gate_checks
from modules.harness.services.tasks import visible
from modules.platform.contract import ChangeKind, ChangeRequest, ChangeStatus, Proposal, change, digest

KIND = ChangeKind.TASK_AUTONOMY
_LABELS = {2: "Sahibinin onayıyla yazar", 3: "Kurallara uyanları kendisi yapar", 4: "Bütün yazmaları kendisi yapar"}


class TaskAutonomyService:
    def __init__(self, scope: TaskScope) -> None:
        self._scope = scope

    async def gate(self, actor: Principal, task_id: UUID) -> tuple[Literal[3, 4], list[GateCheck], UUID | None]:
        """(hedef kademe, kapının satırları, bekleyen istek). Hedef: kademe < 3 ise 3; 3 ya da 4 ise 4 (4'te
        kalma şartı)."""
        async with self._scope(actor.tenant_id) as uow:
            task = visible(actor, await uow.tasks.get(task_id))
            target = FULL if task.level >= AUTONOMOUS else AUTONOMOUS
            checks = (await gate_checks(uow, task, target))[0]
            pending = next((r.id for r in await uow.approvals.list(pending=True)
                            if r.kind == KIND and r.target_ref == str(task.id)), None)
        return target, checks, pending

    async def request(self, actor: Principal, task_id: UUID, note: str | None, level: int = AUTONOMOUS) -> None:
        """Kapı tutuyorsa dört göz isteği (202, `PendingApprovalError`); görev onay bekler. Kademe 4 yalnızca kademe
        3'teki görevden."""
        if level not in (AUTONOMOUS, FULL):
            raise AppError("validation_error", 422, "Kademe: 3 ya da 4")
        async with self._scope(actor.tenant_id) as uow:
            task = visible(actor, await uow.tasks.get(task_id))
            if task.owner_subject != actor.subject:
                raise AppError("forbidden", 403, "Kademeyi görevin sahibi ister (görev onun kimliğiyle çalışır)")
            if task.level >= level:
                raise AppError("validation_error", 422, f"Görev zaten kademe {task.level}'te")
            if level == FULL and task.level != AUTONOMOUS:
                raise AppError("validation_error", 422, "Kademe 4 yalnızca kademe 3'teki görevden istenir")
            checks, frozen = await gate_checks(uow, task, level)
            if not passed(checks):
                raise AppError("task_autonomy_gate", 409, first_failure(checks) or "Kapı tutmuyor")
            needed = Perm.TASK_FULL_AUTONOMY if level == FULL else Perm.TASK_AUTONOMY
            if not [u for u in await uow.users.list() if u.can(needed) and u.subject != actor.subject]:
                raise AppError("four_eyes_needs_two_admins", 409,
                               "Kademe 4'ü isteyenden başka bir kurum sahibi onaylamalı; kurumda başka sahip yok"
                               if level == FULL else
                               "Kademe 3 için isteyenden başka bir yönetici onaylamalı; kurumda başka yönetici yok")
            summary = [change("Kademe", _LABELS.get(task.level, str(task.level)), _LABELS[level])] + [
                change(c.key, "—", c.detail) for c in checks]
            pending = await uow.approvals.propose(actor.subject, Proposal(
                KIND, str(task.id), task.name, {"task_id": str(task.id), "level": level, **frozen},
                digest(frozen), summary, (note or "").strip()[:300] or None))
        raise pending

    async def apply(self, actor: Principal, request: ChangeRequest) -> None:
        """Onaylanan istek (ADR-052 applier): hâl değiştiyse ya da kapı artık tutmuyorsa geçersiz. Kademe 4'ü owner
        onaylar."""
        level = int(request.payload.get("level") or AUTONOMOUS)
        actor.require(Perm.TASK_FULL_AUTONOMY if level == FULL else Perm.TASK_AUTONOMY)
        async with self._scope(actor.tenant_id) as uow:
            task = await uow.tasks.get(UUID(request.target_ref))
            if task is None:
                raise AppError("not_found", 404, "Görev bulunamadı")
            checks, frozen = await gate_checks(uow, task, level)
            if digest(frozen) != request.fingerprint or not passed(checks):
                raise AppError("change_request_stale", 409, "Görev ya da kapı istekten sonra değişti; yeniden iste")
            # Karar değişiklikle aynı işlemde (CY2 K6): istek arada sonuçlandıysa kademe değişmez
            await uow.approvals.decide(request.id, ChangeStatus.APPROVED, actor.subject, None)
            await uow.tasks.set_level(task.id, level)
            await uow.audit.append("task.level_raised", resource=str(task.id), actor_type="user",
                                   detail={"by": actor.subject, "requested_by": request.requested_by, "level": level})

    async def settings(self, actor: Principal) -> tuple[bool, bool]:
        """(kurumun tam otonomi izni, platform izin veriyor mu)."""
        async with self._scope(actor.tenant_id) as uow:
            limits = await uow.effective_limits()
            return await uow.tasks.full_autonomy(), bool(limits[Limit.TASK_FULL_AUTONOMY_ALLOWED])

    async def set_full_autonomy(self, actor: Principal, *, on: bool) -> int:
        """Yalnızca owner (§7.8 istisnası kurum kararıdır). Kapatınca kademe 4 görevler 3'e iner (sayısı döner)."""
        actor.require(Perm.TASK_FULL_AUTONOMY)
        async with self._scope(actor.tenant_id) as uow:
            await uow.tasks.set_full_autonomy(on=on, actor=actor.subject)
            await uow.audit.append("task.full_autonomy_" + ("enabled" if on else "disabled"), actor_type="user",
                                   detail={"by": actor.subject})
            lowered = 0 if on else await self._lower_all(uow, actor, "Kurum tam otonomiyi kapattı")
        if on:
            metrics.observe_full_autonomy_enabled()
        return lowered

    async def stop_full(self, actor: Principal) -> int:
        """Kurumdan tek tık: kademe 4 görevlerin hepsi 3'e iner (owner / admin)."""
        actor.require(Perm.TASK_AUTONOMY)
        async with self._scope(actor.tenant_id) as uow:
            return await self._lower_all(uow, actor, "Tam otonomi kurumca durduruldu")

    async def _lower_all(self, uow: TaskUnit, actor: Principal, reason: str) -> int:
        full = [t for t in await uow.tasks.all() if t.level == FULL]
        for t in full:
            await uow.tasks.set_level(t.id, AUTONOMOUS, reason)
        await uow.audit.append("task.full_autonomy_stopped", actor_type="user",
                               detail={"by": actor.subject, "count": len(full)})
        return len(full)
