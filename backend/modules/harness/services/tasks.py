"""Otonom görevler (OT O1–O2, ADR-073): yönetim ve sahibinin onay kutusu.

Zamanlama DBOS'ta (TaskScheduler); satır ve zamanlama aynı kiracı işleminde: zamanlama kurulamazsa satır yazılmaz.
Yetki (O2 K2): her kullanıcı kendi adına görev açar (yalnızca kullanabildiği asistanla; `tasks_per_user`); owner/admin
kurumdaki bütün görevleri görür, durdurur ve siler; görevi yalnızca sahibi düzenler (görev onun kimliğiyle çalışır).
Kademe 2'de işlem sahibinin onay kutusuna düşer; karar portaldan, sahibine yeni görev anahtarı basılarak verilir.
"""
from __future__ import annotations

import uuid
from collections.abc import Awaitable, Callable, Mapping
from datetime import datetime
from typing import Any
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.jobs import Job
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from modules.harness.contract import TASK_APP, TASK_ONCE_WORKFLOW, TASK_QUEUE, AgentRunStatus
from modules.harness.domain.tasks import AUTONOMOUS, AgentTask, TaskApproval, TaskDraft, TaskRun, TaskTranscript, clean
from modules.harness.ports import TaskRunStarter, TaskScheduler, TaskScope, TaskUnit
from modules.harness.services.task_fire import TaskFire, TaskKey, owner_key, require_found
from modules.studio.contract import can_use

__all__ = ["TaskFire", "TaskService", "task_job"]
HISTORY_MAX = 50


def _manager(actor: Principal) -> bool:
    return actor.can(Perm.TASKS_MANAGE_ALL)


def visible(actor: Principal, task: AgentTask | None) -> AgentTask:
    """Yönetici her görevi, üye yalnızca kendi görevini görür (başkasınınki 404: varlığı sızmaz)."""
    if task is None or not (_manager(actor) or task.owner_subject == actor.subject):
        raise AppError("not_found", 404, "Görev bulunamadı")
    return task


def task_job(tenant_id: UUID, task_id: UUID, level: int | None = None, event_id: UUID | None = None) -> Job:
    """Tek seferlik tetik (Uygula, olay): yalnızca kimlikler ve kademe (§2)."""
    return Job(TASK_APP, TASK_QUEUE, TASK_ONCE_WORKFLOW, f"task-once:{task_id}:{event_id or uuid.uuid4().hex}",
               (tenant_id, task_id, "" if level is None else str(level), str(event_id or "")))



def _result_email_allowed(draft: TaskDraft, limits: Mapping[Limit, int]) -> None:
    """TB3 (K-E): sonucu e-postayla gönderme kurumda açık değilse seçilemez (gönderimde de yeniden bakılır)."""
    if draft.email_result and not limits[Limit.TASK_RESULT_EMAIL]:
        raise AppError("task_result_email_disabled", 409,
                       "Görev sonucunu e-postayla gönderme bu kurumda kapalı (Görev ayarları, kurum sahibi açar)")

# Elle durdurma nedenleri; dışındaki durma kendiliğinden (tetik: üst üste hata, sahibi yok, asistan yayında değil)
MANUAL_PAUSE, TENANT_PAUSE = "Durduruldu", "Kurum genelinde durduruldu"


def auto_paused(task: AgentTask) -> bool:
    """Portal zili "Görev durdu" yalnızca kendiliğinden durana (elle durdurulan bildirim değildir)."""
    return not task.enabled and task.paused_reason not in (None, MANUAL_PAUSE, TENANT_PAUSE)


class TaskService:
    def __init__(self, scope: TaskScope, scheduler: TaskScheduler, task_key: TaskKey | None = None,
                 runs: TaskRunStarter | None = None,
                 live_steps: Callable[[UUID, str], Awaitable[list[dict[str, Any]]]] | None = None) -> None:
        """`task_key`, `runs`: onay kutusundaki karar için (sahibine anahtar, `/v1/runs` onay ucu). `live_steps`:
        süren koşunun adımları (kiracı, thread; GK)."""
        self._scope, self._scheduler, self._task_key, self._runs = scope, scheduler, task_key, runs
        self._live_steps = live_steps

    async def list(self, actor: Principal) -> list[AgentTask]:
        async with self._scope(actor.tenant_id) as uow:
            tasks = await uow.tasks.all()
        return tasks if _manager(actor) else [t for t in tasks if t.owner_subject == actor.subject]

    async def failures_to_pause(self, actor: Principal) -> int:
        """Kurumun "üst üste kaç hatada dur" değeri (portal uyarısı: "bir hata daha olursa durur")."""
        async with self._scope(actor.tenant_id) as uow:
            return (await uow.effective_limits())[Limit.TASK_FAILURES_TO_PAUSE]

    async def get(self, actor: Principal, task_id: UUID) -> AgentTask:
        async with self._scope(actor.tenant_id) as uow:
            return visible(actor, await uow.tasks.get(task_id))

    async def create(self, actor: Principal, draft: TaskDraft) -> AgentTask:
        draft = clean(draft)
        if draft.level >= AUTONOMOUS:
            raise AppError("task_autonomy_request", 409, "Kademe 3–4 yalnızca onay isteğiyle açılır (dört göz)")
        async with self._scope(actor.tenant_id) as uow:
            limits = await uow.effective_limits()
            limit = limits[Limit.TASKS_PER_TENANT]
            if limit == 0:
                raise AppError("tasks_disabled", 409, "Otonom görevler bu kurumda kapalı")
            if await uow.tasks.count() >= limit:
                raise AppError("task_limit_reached", 409, f"En fazla {limit} görev")
            per_user = limits[Limit.TASKS_PER_USER]
            if not _manager(actor) and await uow.tasks.count_owned(actor.subject) >= per_user:
                raise AppError("task_limit_reached", 409, f"Kişi başına en fazla {per_user} görev")
            _result_email_allowed(draft, limits)
            await _usable(uow, actor, draft.assistant_id)
            task = await uow.tasks.create(draft, actor.subject)
            await uow.audit.append("task.created", resource=str(task.id), actor_type="user",
                                   detail={"by": actor.subject, "cron": task.cron, "level": task.level})
            await self._scheduler.create(actor.tenant_id, task.id, task.cron,     # kurulamazsa satır geri alınır
                                         await uow.tenants.timezone())
        return task

    async def update(self, actor: Principal, task_id: UUID, draft: TaskDraft) -> AgentTask:
        draft = clean(draft)
        async with self._scope(actor.tenant_id) as uow:
            current = visible(actor, await uow.tasks.get(task_id))
            if current.owner_subject != actor.subject:
                raise AppError("forbidden", 403, "Görevi yalnızca sahibi düzenler (görev onun kimliğiyle çalışır)")
            if draft.level >= AUTONOMOUS and draft.level != current.level:
                raise AppError("task_autonomy_request", 409, "Kademe 3–4 yalnızca onay isteğiyle açılır (dört göz)")
            if draft.email_result and not current.email_result:
                _result_email_allowed(draft, await uow.effective_limits())
            await _usable(uow, actor, draft.assistant_id)
            task = require_found(await uow.tasks.update(task_id, draft))
            await uow.audit.append("task.updated", resource=str(task_id), actor_type="user",
                                   detail={"by": actor.subject, "cron": task.cron, "level": task.level})
            if task.assistant_id != current.assistant_id:
                # başka asistan: önceki koşuların bağlamı taşınmaz (K5); süreklilik görev belleğinde (AM2)
                await uow.tasks.reset_thread(task_id)
                await uow.tasks.forget(task_id)
            if task.cron != current.cron:
                await self._scheduler.replace(actor.tenant_id, task_id, task.cron, enabled=task.enabled,
                                              timezone=await uow.tenants.timezone())
        return task

    async def delete(self, actor: Principal, task_id: UUID) -> None:
        async with self._scope(actor.tenant_id) as uow:
            visible(actor, await uow.tasks.get(task_id))
            await uow.tasks.delete(task_id)
            await uow.audit.append("task.deleted", resource=str(task_id), actor_type="user",
                                   detail={"by": actor.subject})
            await self._scheduler.delete(task_id)

    async def set_enabled(self, actor: Principal, task_id: UUID, *, enabled: bool) -> AgentTask:
        """Durdur / başlat (görev düzeyinde anında; çalışan koşu kendi sınırlarıyla biter)."""
        async with self._scope(actor.tenant_id) as uow:
            visible(actor, await uow.tasks.get(task_id))
            await uow.tasks.set_enabled(task_id, enabled=enabled, reason=None if enabled else MANUAL_PAUSE)
            await uow.audit.append("task.resumed" if enabled else "task.paused", resource=str(task_id),
                                   actor_type="user", detail={"by": actor.subject})
            await (self._scheduler.resume if enabled else self._scheduler.pause)(task_id)
            task = await uow.tasks.get(task_id)
        return require_found(task)

    async def stop_all(self, actor: Principal) -> int:
        """Kurum düzeyinde durdurma: bütün görevler durur (owner/admin)."""
        actor.require(Perm.TASKS_MANAGE_ALL)
        async with self._scope(actor.tenant_id) as uow:
            running = [t for t in await uow.tasks.all() if t.enabled]
            for t in running:
                await uow.tasks.set_enabled(t.id, enabled=False, reason=TENANT_PAUSE)
                await self._scheduler.pause(t.id)
            await uow.audit.append("task.all_paused", actor_type="user",
                                   detail={"by": actor.subject, "count": len(running)})
        return len(running)

    async def run_now(self, actor: Principal, task_id: UUID, *, apply: bool = False) -> None:
        """Elle tetikleme: zamanlamanın aynı yolu (aynı denetimler). `apply`: kademe 1 görevin önerilerini bu kez
        onaylı (kademe 2) çalıştır — yazma işlemleri sahibinin onay kutusuna düşer."""
        async with self._scope(actor.tenant_id) as uow:
            task = visible(actor, await uow.tasks.get(task_id))
            if not task.enabled:
                raise AppError("task_paused", 409, "Görev durdurulmuş; önce başlat")
            await uow.audit.append("task.run_requested", resource=str(task_id), actor_type="user",
                                   detail={"by": actor.subject, **({"apply": True} if apply else {})})
            if apply:
                await uow.jobs.enqueue(task_job(actor.tenant_id, task_id, level=2))
        if not apply:
            await self._scheduler.trigger(task_id)

    async def history(self, actor: Principal, task_id: UUID, limit: int = 20) -> list[TaskRun]:
        async with self._scope(actor.tenant_id) as uow:
            visible(actor, await uow.tasks.get(task_id))
            return await uow.tasks.history(task_id, min(max(limit, 1), HISTORY_MAX))

    async def transcript(self, actor: Principal, task_id: UUID, run_id: UUID) -> TaskTranscript:
        """Koşunun dökümü (GK): içerik görevin sahibinin; yönetici Analitik'te içeriksiz teşhisi görür. Biten koşunun
        adımları koşu kaydında, sürenin checkpoint'te."""
        async with self._scope(actor.tenant_id) as uow:
            task = await uow.tasks.get(task_id)
            if task is None or task.owner_subject != actor.subject:
                raise AppError("not_found", 404, "Görev bulunamadı")
            record = await uow.tasks.run_record(task_id, run_id)
        if record is None:
            raise AppError("not_found", 404, "Koşu bulunamadı")
        output = record.output or {}
        steps = list(output.get("steps") or [])
        if (record.status in (AgentRunStatus.QUEUED, AgentRunStatus.RUNNING) and record.thread_id
                and self._live_steps is not None):
            steps = await self._live_steps(actor.tenant_id, str(record.thread_id))
        return TaskTranscript(record.status, tuple(steps), output.get("text"), tuple(output.get("files") or ()),
                              record.error_code, tuple(output.get("sources") or ()))

    async def memory(self, actor: Principal, task_id: UUID) -> list[tuple[str, str, datetime]]:
        """Görev belleği (OT O4): görevin gördüğü herkes okur (sahibi, yönetici)."""
        async with self._scope(actor.tenant_id) as uow:
            visible(actor, await uow.tasks.get(task_id))
            return await uow.tasks.memory(task_id)

    async def forget(self, actor: Principal, task_id: UUID, key: str) -> None:
        async with self._scope(actor.tenant_id) as uow:
            visible(actor, await uow.tasks.get(task_id))
            if not await uow.tasks.forget(task_id, key):
                raise AppError("not_found", 404, "Kayıt bulunamadı")
            await uow.audit.append("task.memory_forgotten", resource=str(task_id), actor_type="user",
                                   detail={"by": actor.subject})

    async def weekly(self, actor: Principal) -> tuple[int, int, int]:
        """Son 7 gün (OT O4): görünen görevlerin onaysız yazma, başarısız, iniş toplamı (yönetici kurum, üye kendi)."""
        async with self._scope(actor.tenant_id) as uow:
            answer_s = (await uow.effective_limits())[Limit.TOOL_CALL_TIMEOUT_S]
            rows = await uow.tasks.weekly(None if _manager(actor) else actor.subject, answer_s)
        return sum(r[1] for r in rows), sum(r[2] for r in rows), sum(r[3] for r in rows)

    async def approvals(self, actor: Principal) -> list[TaskApproval]:
        """Onay kutusu: kendi görevlerinin onay bekleyen işlemleri (karar yalnızca sahibin)."""
        async with self._scope(actor.tenant_id) as uow:
            return await uow.tasks.awaiting(actor.subject)

    async def decide(self, actor: Principal, run_id: UUID, action_id: UUID, decision: dict[str, Any]) -> None:
        """Karar sahibinin: portal ona yeni görev anahtarı basar, koşu `/v1/runs` onay ucuyla arka planda sürer."""
        if not await self._act(actor.tenant_id, actor.subject, action_id, decision, run_id):
            raise AppError("mcp_action_not_found", 404, "Onay bekleyen işlem bulunamadı")

    async def resume_after_second(self, tenant_id: UUID, owner: str, action_id: UUID) -> bool:
        """Dört göz (KK-B): ikinci kişi onaylayınca görevin koşusu sahibi adına sürer. Görev işlemi değilse False."""
        return await self._act(tenant_id, owner, action_id, {"decision": "approve"})

    async def _act(self, tenant_id: UUID, owner: str, action_id: UUID, decision: dict[str, Any],
                   run_id: UUID | None = None) -> bool:
        if self._task_key is None or self._runs is None:
            raise RuntimeError("görev onayı bağlanmadı (task_key, runs)")
        async with self._scope(tenant_id) as uow:
            waiting = next((a for a in await uow.tasks.awaiting(owner)
                            if (run_id is None or a.run_id == run_id) and str(a.action.get("id")) == str(action_id)),
                           None)
            if waiting is None:
                return False
            task = require_found(await uow.tasks.get(waiting.task_id))
            key = await owner_key(uow, task, self._task_key, 2)
            await uow.audit.append("task.action_decided", resource=str(task.id), actor_type="user",
                                   detail={"by": owner, "run": str(waiting.run_id),
                                           "decision": decision.get("decision")})
        if key is None:
            raise AppError("tenant_not_active", 403, "Kurum hesabı etkin değil")
        await self._runs.act(key, waiting.run_id, action_id, decision)
        return True


async def _usable(uow: TaskUnit, actor: Principal, assistant_id: UUID) -> None:
    """Görev yalnızca yayındaki, arşivde olmayan ve oluşturanın kullanabildiği asistanla (AY)."""
    assistant = await uow.assistants.get(assistant_id)
    if assistant is None or not can_use(manager=_manager(actor), groups=actor.groups, grants=assistant.grants):
        raise AppError("assistant_not_found", 404, "Asistan bulunamadı")
    if assistant.published_version is None or assistant.archived_at is not None:
        raise AppError("task_assistant_unpublished", 409, "Görev yalnızca yayındaki asistanla çalışır")
