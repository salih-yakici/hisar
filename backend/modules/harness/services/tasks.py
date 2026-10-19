"""Otonom görevler (OT O1, ADR-073): yönetim (owner/admin, K2) ve tetikleme.

Zamanlama DBOS'ta (TaskScheduler); satır ve zamanlama aynı kiracı işleminde: zamanlama kurulamazsa satır yazılmaz.
Tetikleme (`fire`) portal-api'nin zamanlanmış iş akışından gelir: sahibi hâlâ kurumda mı, asistan yayında ve ona
açık mı, günlük sınır, üst üste hata — tutmazsa görev durur ve sahibine bildirim gider; tutarsa sahibine görev
anahtarı basılır ve arka plan koşusu (`/v1/runs`) başlar. Görev kademe 0'dır: koşuda yazma araçları verilmez.
"""
from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal, Role
from hisar_core.limits import Limit
from modules.harness.domain.tasks import FAILURES_TO_PAUSE, AgentTask, TaskDraft, TaskRun, clean
from modules.harness.ports import TaskRunStarter, TaskScheduler, TaskScope
from modules.platform.contract import Notice, notify_job
from modules.studio.contract import can_use

log = logging.getLogger("hisar.tasks")
HISTORY_MAX = 50
TaskKey = Callable[[UUID, str, str, str, tuple[str, ...], bool, UUID, int], Awaitable[str]]


class TaskService:
    def __init__(self, scope: TaskScope, scheduler: TaskScheduler) -> None:
        self._scope, self._scheduler = scope, scheduler

    async def list(self, actor: Principal) -> list[AgentTask]:
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            return await uow.tasks.all()

    async def get(self, actor: Principal, task_id: UUID) -> AgentTask:
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            return _found(await uow.tasks.get(task_id))

    async def create(self, actor: Principal, draft: TaskDraft) -> AgentTask:
        actor.require_role(Role.OWNER, Role.ADMIN)
        draft = clean(draft)
        async with self._scope(actor.tenant_id) as uow:
            limit = (await uow.effective_limits())[Limit.TASKS_PER_TENANT]
            if limit == 0:
                raise AppError("tasks_disabled", 409, "Otonom görevler bu kurumda kapalı")
            if await uow.tasks.count() >= limit:
                raise AppError("task_limit_reached", 409, f"En fazla {limit} görev")
            await _published(uow, draft.assistant_id)
            task = await uow.tasks.create(draft, actor.subject)
            await uow.audit.append("task.created", resource=str(task.id), actor_type="user",
                                   detail={"by": actor.subject, "cron": task.cron})
            await self._scheduler.create(actor.tenant_id, task.id, task.cron)   # kurulamazsa satır geri alınır
        return task

    async def update(self, actor: Principal, task_id: UUID, draft: TaskDraft) -> AgentTask:
        actor.require_role(Role.OWNER, Role.ADMIN)
        draft = clean(draft)
        async with self._scope(actor.tenant_id) as uow:
            current = _found(await uow.tasks.get(task_id))
            await _published(uow, draft.assistant_id)
            task = _found(await uow.tasks.update(task_id, draft))
            await uow.audit.append("task.updated", resource=str(task_id), actor_type="user",
                                   detail={"by": actor.subject, "cron": task.cron})
            if task.cron != current.cron:
                await self._scheduler.replace(actor.tenant_id, task_id, task.cron, task.enabled)
        return task

    async def delete(self, actor: Principal, task_id: UUID) -> None:
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            _found(await uow.tasks.get(task_id))
            await uow.tasks.delete(task_id)
            await uow.audit.append("task.deleted", resource=str(task_id), actor_type="user",
                                   detail={"by": actor.subject})
            await self._scheduler.delete(task_id)

    async def set_enabled(self, actor: Principal, task_id: UUID, enabled: bool) -> AgentTask:
        """Durdur / başlat (görev düzeyinde anında; çalışan koşu kendi sınırlarıyla biter)."""
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            _found(await uow.tasks.get(task_id))
            await uow.tasks.set_enabled(task_id, enabled, None if enabled else "Yönetici durdurdu")
            await uow.audit.append("task.resumed" if enabled else "task.paused", resource=str(task_id),
                                   actor_type="user", detail={"by": actor.subject})
            await (self._scheduler.resume if enabled else self._scheduler.pause)(task_id)
            task = await uow.tasks.get(task_id)
        assert task is not None
        return task

    async def stop_all(self, actor: Principal) -> int:
        """Kurum düzeyinde durdurma: bütün görevler durur."""
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            running = [t for t in await uow.tasks.all() if t.enabled]
            for t in running:
                await uow.tasks.set_enabled(t.id, False, "Kurum genelinde durduruldu")
                await self._scheduler.pause(t.id)
            await uow.audit.append("task.all_paused", actor_type="user",
                                   detail={"by": actor.subject, "count": len(running)})
        return len(running)

    async def run_now(self, actor: Principal, task_id: UUID) -> None:
        """Elle tetikleme: zamanlamanın aynı yolu (aynı denetimler)."""
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            task = _found(await uow.tasks.get(task_id))
            if not task.enabled:
                raise AppError("task_paused", 409, "Görev durdurulmuş; önce başlat")
            await uow.audit.append("task.run_requested", resource=str(task_id), actor_type="user",
                                   detail={"by": actor.subject})
        await self._scheduler.trigger(task_id)

    async def history(self, actor: Principal, task_id: UUID, limit: int = 20) -> list[TaskRun]:
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            _found(await uow.tasks.get(task_id))
            return await uow.tasks.history(task_id, min(max(limit, 1), HISTORY_MAX))


class TaskFire:
    """Zamanlanmış iş akışının adımı (portal-api; görev anahtarını yalnızca o basar)."""

    def __init__(self, scope: TaskScope, scheduler: TaskScheduler, task_key: TaskKey,
                 runs: TaskRunStarter) -> None:
        self._scope, self._scheduler, self._task_key, self._runs = scope, scheduler, task_key, runs

    async def fire(self, tenant_id: UUID, task_id: UUID) -> str:
        """Sonuç: started | paused | skipped | missing (iş akışı adımının dönüşü; içerik yok)."""
        async with self._scope(tenant_id) as uow:
            task = await uow.tasks.get(task_id)
            if task is None:                        # görev silinmiş, zamanlama kalmış
                await self._scheduler.delete(task_id)
                return "missing"
            if not task.enabled:
                return "skipped"
            limits = await uow.effective_limits()
            if limits[Limit.TASKS_PER_TENANT] == 0:
                return await self._pause(uow, task, "Otonom görevler bu kurumda kapalı")
            if await uow.tasks.runs_today() >= limits[Limit.TASK_RUNS_PER_DAY]:
                log.warning("task.daily_limit")
                return "skipped"                    # yarın yeniden; görev durmaz
            recent = await uow.tasks.recent_statuses(task_id, FAILURES_TO_PAUSE)
            if len(recent) == FAILURES_TO_PAUSE and all(s == "error" for s in recent):
                return await self._pause(uow, task, f"Üst üste {FAILURES_TO_PAUSE} koşu başarısız oldu")
            owner = await uow.users.get_by_subject(task.owner_subject)
            if owner is None:
                return await self._pause(uow, task, "Görevin sahibi artık kurumda değil")
            assistant = await uow.assistants.get(task.assistant_id)
            if assistant is None or assistant.published_version is None:
                return await self._pause(uow, task, "Asistan silinmiş ya da yayında değil")
            if assistant.archived_at is not None:
                return await self._pause(uow, task, "Asistan arşivde")
            manager = owner.role in (Role.OWNER, Role.ADMIN)
            if not can_use(manager, owner.groups, assistant.allowed_groups):
                return await self._pause(uow, task, "Görevin sahibi bu asistanı artık kullanamıyor")
            team, tenant = await uow.tenants.litellm_team(), await uow.tenants.get()
        if team is None or tenant is None:
            return "skipped"                        # kurum etkin değil
        key = await self._task_key(tenant_id, team, tenant.slug, owner.subject, owner.groups, manager, task_id,
                                   task.level)
        run_id = await self._runs.start(key, assistant.slug, task.instructions)
        async with self._scope(tenant_id) as uow:
            await uow.tasks.record_fire(task_id, run_id)
        log.info("task.started")
        return "started"

    async def _pause(self, uow, task: AgentTask, reason: str) -> str:
        """Görev durur, sahibine bildirim gider (iş yalnızca kimlik taşır; neden portalda görünür)."""
        await uow.tasks.set_enabled(task.id, False, reason)
        await uow.audit.append("task.auto_paused", resource=str(task.id), actor_type="system",
                               detail={"reason": reason})
        owner = await uow.users.get_by_subject(task.owner_subject)
        if owner is not None:
            await uow.jobs.enqueue(notify_job(owner.tenant_id, Notice.TASK_PAUSED, str(task.id), owner.id))
        await self._scheduler.pause(task.id)
        log.warning("task.auto_paused")
        return "paused"


async def _published(uow, assistant_id: UUID) -> None:
    assistant = await uow.assistants.get(assistant_id)
    if assistant is None:
        raise AppError("not_found", 404, "Asistan bulunamadı")
    if assistant.published_version is None or assistant.archived_at is not None:
        raise AppError("task_assistant_unpublished", 409, "Görev yalnızca yayındaki asistanla çalışır")


def _found(task: AgentTask | None) -> AgentTask:
    if task is None:
        raise AppError("not_found", 404, "Görev bulunamadı")
    return task
