"""Otonom görevler (OT O1, ADR-073; owner/admin, K2): /tasks. Zamanlama DBOS'ta; koşu agent-service'te."""
from dataclasses import asdict
from uuid import UUID

from fastapi import APIRouter, Depends, Response

from apps.portal_api.api.harness.schemas import TaskIn, TaskOut, TaskRunOut, TasksStoppedOut
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.wiring.tasks import get_task_service
from hisar_core.identity import Principal
from modules.harness.domain.tasks import AgentTask, TaskDraft
from modules.harness.services.tasks import TaskService

router = APIRouter(prefix="/tasks")


def _out(t: AgentTask) -> TaskOut:
    return TaskOut(**asdict(t))


def _draft(body: TaskIn) -> TaskDraft:
    return TaskDraft(body.name, body.assistant_id, body.instructions, body.cron, body.notify, body.level)


@router.get("", response_model=list[TaskOut])
async def list_tasks(principal: Principal = Depends(current_principal), svc: TaskService = Depends(get_task_service)):
    return [_out(t) for t in await svc.list(principal)]


@router.post("", response_model=TaskOut, status_code=201)
async def create(body: TaskIn, principal: Principal = Depends(current_principal),
                 svc: TaskService = Depends(get_task_service)):
    return _out(await svc.create(principal, _draft(body)))


@router.post("/stop-all", response_model=TasksStoppedOut)
async def stop_all(principal: Principal = Depends(current_principal), svc: TaskService = Depends(get_task_service)):
    """Kurum düzeyinde durdurma: bütün görevler durur."""
    return TasksStoppedOut(count=await svc.stop_all(principal))


@router.get("/{task_id}", response_model=TaskOut)
async def get(task_id: UUID, principal: Principal = Depends(current_principal),
              svc: TaskService = Depends(get_task_service)):
    return _out(await svc.get(principal, task_id))


@router.put("/{task_id}", response_model=TaskOut)
async def update(task_id: UUID, body: TaskIn, principal: Principal = Depends(current_principal),
                 svc: TaskService = Depends(get_task_service)):
    return _out(await svc.update(principal, task_id, _draft(body)))


@router.delete("/{task_id}", status_code=204)
async def delete(task_id: UUID, principal: Principal = Depends(current_principal),
                 svc: TaskService = Depends(get_task_service)):
    await svc.delete(principal, task_id)
    return Response(status_code=204)


@router.post("/{task_id}/pause", response_model=TaskOut)
async def pause(task_id: UUID, principal: Principal = Depends(current_principal),
                svc: TaskService = Depends(get_task_service)):
    return _out(await svc.set_enabled(principal, task_id, False))


@router.post("/{task_id}/resume", response_model=TaskOut)
async def resume(task_id: UUID, principal: Principal = Depends(current_principal),
                 svc: TaskService = Depends(get_task_service)):
    return _out(await svc.set_enabled(principal, task_id, True))


@router.post("/{task_id}/run", status_code=202)
async def run_now(task_id: UUID, principal: Principal = Depends(current_principal),
                  svc: TaskService = Depends(get_task_service)):
    """Şimdi çalıştır: zamanlamanın aynı yolu (aynı denetimler); koşu geçmişte görünür."""
    await svc.run_now(principal, task_id)
    return Response(status_code=202)


@router.get("/{task_id}/runs", response_model=list[TaskRunOut])
async def history(task_id: UUID, limit: int = 20, principal: Principal = Depends(current_principal),
                  svc: TaskService = Depends(get_task_service)):
    return [TaskRunOut(**asdict(r)) for r in await svc.history(principal, task_id, limit)]
