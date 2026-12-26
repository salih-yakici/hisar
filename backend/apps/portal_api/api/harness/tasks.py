"""Otonom görevler (OT O1, ADR-073; owner/admin, K2): /tasks. Zamanlama DBOS'ta; koşu agent-service'te."""
from dataclasses import asdict
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response

from apps.portal_api.api.harness.schemas import (
    TaskApprovalOut,
    TaskAutonomyIn,
    TaskAutonomyOut,
    TaskDecisionIn,
    TaskEventOut,
    TaskGateCheckOut,
    TaskIn,
    TaskLimitIn,
    TaskLimitOut,
    TaskLimitResetIn,
    TaskLimitsOut,
    TaskMemoryOut,
    TaskOut,
    TaskRunOut,
    TaskSettingsIn,
    TaskSettingsOut,
    TasksStoppedOut,
    TaskTranscriptOut,
    TaskTriggerIn,
    TaskTriggerOut,
    TaskWeeklyOut,
)
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.wiring.tasks import get_task_autonomy, get_task_limits, get_task_service, get_task_triggers
from hisar_core.headers import SIGNATURE_HEADER
from hisar_core.http import IdempotencyKey
from hisar_core.identity import Principal
from modules.harness.domain.autonomy import passed
from modules.harness.domain.tasks import AgentTask, TaskDraft
from modules.harness.services.task_autonomy import TaskAutonomyService
from modules.harness.services.task_limits import TaskLimitsService
from modules.harness.services.task_triggers import TaskTriggers
from modules.harness.services.tasks import TaskService, auto_paused

router = APIRouter(prefix="/tasks")
# Dış sistemin tetiği (OT O2): API ana makinesinde, oturumsuz; kimlik imza ya da gizli adres
public = APIRouter(prefix="/v1/tasks")


def _out(t: AgentTask, actor: Principal, failures_to_pause: int = 3) -> TaskOut:
    return TaskOut(**asdict(t), mine=t.owner_subject == actor.subject, failures_to_pause=failures_to_pause,
                   auto_paused=auto_paused(t))


def _draft(body: TaskIn) -> TaskDraft:
    return TaskDraft(body.name, body.assistant_id, body.instructions, body.cron, body.notify, body.level,
                     body.email_result)


@router.get("", response_model=list[TaskOut])
async def list_tasks(principal: Principal = Depends(current_principal), svc: TaskService = Depends(get_task_service)):
    limit = await svc.failures_to_pause(principal)
    return [_out(t, principal, limit) for t in await svc.list(principal)]


@router.post("", response_model=TaskOut, status_code=201)
async def create(body: TaskIn, principal: Principal = Depends(current_principal),
                 svc: TaskService = Depends(get_task_service)):
    return _out(await svc.create(principal, _draft(body)), principal)


@router.post("/stop-all", response_model=TasksStoppedOut)
async def stop_all(principal: Principal = Depends(current_principal), svc: TaskService = Depends(get_task_service)):
    """Kurum düzeyinde durdurma: bütün görevler durur."""
    return TasksStoppedOut(count=await svc.stop_all(principal))


@router.get("/limits", response_model=TaskLimitsOut)
async def task_limits(principal: Principal = Depends(current_principal),
                      svc: TaskLimitsService = Depends(get_task_limits)):
    """Kurumun görev ayarları (OT O4 §10): kademe 3–4 eşikleri, korumalar (owner değiştirir), platform (operatörün)."""
    rows, autonomous = await svc.view(principal)
    return TaskLimitsOut(limits=[TaskLimitOut.model_validate(r) for r in rows], autonomous_tasks=autonomous)


@router.put("/limits/{key}", status_code=204)
async def set_task_limit(key: str, body: TaskLimitIn, principal: Principal = Depends(current_principal),
                         svc: TaskLimitsService = Depends(get_task_limits)):
    """Yalnızca owner; platform aralığı içinde; gerekçe isteğe bağlı, değişiklik denetimde."""
    await svc.change(principal, key, body.value, body.reason)
    return Response(status_code=204)


@router.post("/limits/{key}/reset", status_code=204)
async def reset_task_limit(key: str, body: TaskLimitResetIn, principal: Principal = Depends(current_principal),
                           svc: TaskLimitsService = Depends(get_task_limits)):
    await svc.reset(principal, key, body.reason)
    return Response(status_code=204)


@router.get("/weekly", response_model=TaskWeeklyOut)
async def weekly(principal: Principal = Depends(current_principal), svc: TaskService = Depends(get_task_service)):
    """Son 7 gün özeti (OT O4): yönetici kurumun, üye kendi görevlerinin."""
    writes, failed, lowered = await svc.weekly(principal)
    return TaskWeeklyOut(auto_writes=writes, failed=failed, lowered=lowered)


@router.get("/settings", response_model=TaskSettingsOut)
async def task_settings(principal: Principal = Depends(current_principal),
                        svc: TaskAutonomyService = Depends(get_task_autonomy)):
    """Kurumun görev ayarı (OT O4): tam otonomi izni."""
    on, allowed = await svc.settings(principal)
    return TaskSettingsOut(full_autonomy=on, platform_allows=allowed)


@router.put("/settings", response_model=TaskSettingsOut)
async def save_task_settings(body: TaskSettingsIn, principal: Principal = Depends(current_principal),
                             svc: TaskAutonomyService = Depends(get_task_autonomy)):
    """Yalnızca owner; kapatınca kademe 4 görevler 3'e iner."""
    lowered = await svc.set_full_autonomy(principal, on=body.full_autonomy)
    on, allowed = await svc.settings(principal)
    return TaskSettingsOut(full_autonomy=on, platform_allows=allowed, lowered=lowered)


@router.post("/full-autonomy/stop", response_model=TasksStoppedOut)
async def stop_full_autonomy(principal: Principal = Depends(current_principal),
                             svc: TaskAutonomyService = Depends(get_task_autonomy)):
    """Kurumdan tek tık (owner / admin): kademe 4 görevlerin hepsi kademe 3'e iner."""
    return TasksStoppedOut(count=await svc.stop_full(principal))


@router.get("/approvals", response_model=list[TaskApprovalOut])
async def approvals(principal: Principal = Depends(current_principal), svc: TaskService = Depends(get_task_service)):
    """Onay kutusu (OT O2): kendi görevlerinin onay bekleyen işlemleri."""
    out: list[TaskApprovalOut] = []
    for a in await svc.approvals(principal):
        action = a.action
        try:
            action_id = UUID(str(action.get("id")))
        except ValueError:
            continue
        expires = action.get("expires_at")
        out.append(TaskApprovalOut.of(a, action_id=action_id, connection=str(action.get("connection") or ""),
                                      tool=str(action.get("tool") or ""), arguments=action.get("arguments") or {},
                                      expires_at=expires, four_eyes=action.get("four_eyes") is True,
                                      outcome_unknown_before=action.get("outcome_unknown_before") is True))
    return out


@router.post("/approvals/{run_id}/{action_id}", status_code=202)
async def decide(run_id: UUID, action_id: UUID, body: TaskDecisionIn,
                 principal: Principal = Depends(current_principal), svc: TaskService = Depends(get_task_service)):
    """Karar sahibinin; koşu arka planda kaldığı yerden sürer (ret: işlem yapılmaz)."""
    await svc.decide(principal, run_id, action_id, body.model_dump(exclude_none=True))
    return Response(status_code=202)


@router.get("/{task_id}", response_model=TaskOut)
async def get(task_id: UUID, principal: Principal = Depends(current_principal),
              svc: TaskService = Depends(get_task_service)):
    return _out(await svc.get(principal, task_id), principal, await svc.failures_to_pause(principal))


@router.put("/{task_id}", response_model=TaskOut)
async def update(task_id: UUID, body: TaskIn, principal: Principal = Depends(current_principal),
                 svc: TaskService = Depends(get_task_service)):
    return _out(await svc.update(principal, task_id, _draft(body)), principal)


@router.delete("/{task_id}", status_code=204)
async def delete(task_id: UUID, principal: Principal = Depends(current_principal),
                 svc: TaskService = Depends(get_task_service)):
    await svc.delete(principal, task_id)
    return Response(status_code=204)


@router.post("/{task_id}/pause", response_model=TaskOut)
async def pause(task_id: UUID, principal: Principal = Depends(current_principal),
                svc: TaskService = Depends(get_task_service)):
    return _out(await svc.set_enabled(principal, task_id, enabled=False), principal)


@router.post("/{task_id}/resume", response_model=TaskOut)
async def resume(task_id: UUID, principal: Principal = Depends(current_principal),
                 svc: TaskService = Depends(get_task_service)):
    return _out(await svc.set_enabled(principal, task_id, enabled=True), principal)


@router.post("/{task_id}/run", status_code=202)
async def run_now(task_id: UUID, principal: Principal = Depends(current_principal),
                  svc: TaskService = Depends(get_task_service)):
    """Şimdi çalıştır: zamanlamanın aynı yolu (aynı denetimler); koşu geçmişte görünür."""
    await svc.run_now(principal, task_id)
    return Response(status_code=202)


@router.post("/{task_id}/apply", status_code=202)
async def apply(task_id: UUID, principal: Principal = Depends(current_principal),
                svc: TaskService = Depends(get_task_service)):
    """Kademe 1 görevin önerilerini bu kez onaylı çalıştır: yazma işlemleri sahibinin onay kutusuna düşer."""
    await svc.run_now(principal, task_id, apply=True)
    return Response(status_code=202)


@router.get("/{task_id}/autonomy", response_model=TaskAutonomyOut)
async def autonomy_gate(task_id: UUID, principal: Principal = Depends(current_principal),
                        svc: TaskAutonomyService = Depends(get_task_autonomy)):
    """Kademe 3'ün kapısı (OT O3): kural, ölçüm, araç sorusu, kimlik."""
    target, checks, pending = await svc.gate(principal, task_id)
    return TaskAutonomyOut(target_level=target, checks=[TaskGateCheckOut.model_validate(c) for c in checks],
                           passed=passed(checks),
                           pending_request_id=pending)


@router.post("/{task_id}/autonomy", status_code=202)
async def request_autonomy(task_id: UUID, body: TaskAutonomyIn, principal: Principal = Depends(current_principal),
                           svc: TaskAutonomyService = Depends(get_task_autonomy)):
    """Kademe 3 isteği (dört göz): yanıt 202 + değişiklik isteği; başka bir yönetici onaylayınca görev kademe 3."""
    await svc.request(principal, task_id, body.note, body.level)


@router.post("/{task_id}/trigger", response_model=TaskTriggerOut)
async def configure_trigger(task_id: UUID, body: TaskTriggerIn, principal: Principal = Depends(current_principal),
                            triggers: TaskTriggers = Depends(get_task_triggers)):
    """Olay tetikleyicisi: imzalı (sır bir kez gösterilir), gizli adres (yalnızca yönetici) ya da kapalı."""
    return TaskTriggerOut(**await triggers.configure(principal, task_id, body.mode))


async def _receive(request: Request, tenant_id: UUID, task_id: UUID, token: str | None, triggers: TaskTriggers,
                   idempotency_key: str | None) -> TaskEventOut:
    raw = await request.body()
    return TaskEventOut(event_id=await triggers.receive(
        tenant_id, task_id, raw, request.headers.get(SIGNATURE_HEADER), token, idempotency_key))


@public.post("/{tenant_id}/{task_id}/trigger", response_model=TaskEventOut, status_code=202)
async def trigger(tenant_id: UUID, task_id: UUID, request: Request, idempotency_key: IdempotencyKey = None,
                  triggers: TaskTriggers = Depends(get_task_triggers)):
    """İmzalı olay (`X-Hisar-Signature: t=…,v1=…`, giden webhook'la aynı biçim); gövde JSON ≤ 16 KB."""
    return await _receive(request, tenant_id, task_id, None, triggers, idempotency_key)


@public.post("/{tenant_id}/{task_id}/trigger/{token}", response_model=TaskEventOut, status_code=202)
async def trigger_by_url(tenant_id: UUID, task_id: UUID, token: str, request: Request,
                         idempotency_key: IdempotencyKey = None, triggers: TaskTriggers = Depends(get_task_triggers)):
    """Gizli adresli olay (imza gönderemeyen sistemler; yöneticinin seçimi)."""
    return await _receive(request, tenant_id, task_id, token, triggers, idempotency_key)


@router.get("/{task_id}/memory", response_model=list[TaskMemoryOut])
async def task_memory(task_id: UUID, principal: Principal = Depends(current_principal),
                      svc: TaskService = Depends(get_task_service)):
    """Görev belleği (OT O4): görevin koşular arası kaydettiği notlar."""
    return [TaskMemoryOut(key=k, note=n, updated_at=u) for k, n, u in await svc.memory(principal, task_id)]


@router.delete("/{task_id}/memory/{key}", status_code=204)
async def forget_memory(task_id: UUID, key: str, principal: Principal = Depends(current_principal),
                        svc: TaskService = Depends(get_task_service)):
    await svc.forget(principal, task_id, key)
    return Response(status_code=204)


@router.get("/{task_id}/runs/{run_id}/transcript", response_model=TaskTranscriptOut)
async def transcript(task_id: UUID, run_id: UUID, principal: Principal = Depends(current_principal),
                     svc: TaskService = Depends(get_task_service)):
    """Koşunun dökümü (GK): plan, adımlar, cevap; yalnızca görevin sahibine. Koşu sürerken yoklanır."""
    return TaskTranscriptOut(**asdict(await svc.transcript(principal, task_id, run_id)))


@router.get("/{task_id}/runs", response_model=list[TaskRunOut])
async def history(task_id: UUID, limit: int = 20, principal: Principal = Depends(current_principal),
                  svc: TaskService = Depends(get_task_service)):
    return [TaskRunOut(**asdict(r)) for r in await svc.history(principal, task_id, limit)]
