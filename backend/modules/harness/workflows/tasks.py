"""Otonom görev iş akışı (OT O1, ADR-073): DBOS zamanlayıcısının görev başına çağırdığı iş akışı; portal-api'nin
süreç içi işçisinde, `tasks` kuyruğu (görev anahtarını yalnızca portal-api basar). Bağlam yalnızca kimlikler (§2).

Tek adım: denetle ve arka plan koşusunu başlat (`TaskFire.fire`). Adım yeniden denenmez: aynı tetikte iki koşu
başlamasın (DBOS adımı kaydeder; işçi düşerse tamamlanmış adım tekrar koşmaz). Hata metni DBOS'a yazılmaz."""
from __future__ import annotations

import logging
from datetime import datetime
from typing import Any
from uuid import UUID

from dbos import DBOS

from hisar_core.errors import AppError
from hisar_core.log import tenant_id_var
from modules.harness.contract import ON_TENANT_TIMEZONE_CHANGED, TASK_ONCE_WORKFLOW, TASK_WORKFLOW
from modules.harness.services.task_fire import TaskFire

log = logging.getLogger("hisar.tasks")
_fire: TaskFire | None = None


def bind(fire: TaskFire) -> None:
    """Süreç açılışında bağlanır (apps.portal_api.main)."""
    global _fire  # noqa: PLW0603 DZ2 taban (ADR-094)
    _fire = fire


@DBOS.step()
async def _run(tenant_id: str, task_id: str, level: str = "", event_id: str = "") -> str:
    if _fire is None:
        raise RuntimeError("görev iş akışı bağlanmadı (apps.portal_api.main)")
    tenant_id_var.set(tenant_id)
    try:
        return await _fire.fire(UUID(tenant_id), UUID(task_id), int(level) if level.isdigit() else None,
                                UUID(event_id) if event_id else None)
    except AppError as exc:                     # asistan servisi yok, sınır doldu…: koşu açılmadı
        log.warning("task.fire_failed", extra={"error_code": exc.code})
        return "failed"


@DBOS.workflow(name=TASK_ONCE_WORKFLOW)
async def run_task_once(tenant_id: str, task_id: str, level: str, event_id: str) -> str:
    """Tek seferlik tetik (OT O2): "Uygula" (kademe 2) ya da gelen olay; zamanlamayla aynı adım."""
    return await _run(tenant_id, task_id, level, event_id)


@DBOS.workflow(name=TASK_WORKFLOW)
async def run_task(scheduled_at: datetime, context: Any) -> str:
    ctx = context if isinstance(context, dict) else {}
    if not (ctx.get("tenant_id") and ctx.get("task_id")):
        return "invalid"
    return await _run(str(ctx["tenant_id"]), str(ctx["task_id"]), str(ctx.get("level") or ""),
                      str(ctx.get("event_id") or ""))


@DBOS.step(retries_allowed=True, max_attempts=5, interval_seconds=5, backoff_rate=2)
async def _reschedule(tenant_id: str) -> int:
    if _fire is None:
        raise RuntimeError("görev iş akışı bağlanmadı (apps.portal_api.main)")
    return await _fire.reschedule(UUID(tenant_id))


@DBOS.workflow(name=ON_TENANT_TIMEZONE_CHANGED)
async def on_tenant_timezone_changed(tenant_id: str) -> int:
    """Kurumun saat dilimi değişti (platform olayı, DZ3 A5): görevlerin cron kayıtları yeni dilimle."""
    return await _reschedule(tenant_id)
