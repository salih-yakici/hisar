"""Otonom görev iş akışı (OT O1, ADR-073): DBOS zamanlayıcısının görev başına çağırdığı iş akışı; portal-api'nin
süreç içi işçisinde, `harness.tasks` kuyruğu (görev anahtarını yalnızca portal-api basar). Bağlam yalnızca kimlikler
(§2).

Tek adım: denetle ve arka plan koşusunu başlat (`TaskFire.fire`). Süreç koşu açıldıktan sonra, adım kaydedilmeden
düşerse DBOS adımı yeniden koşar: iş akışı kimliği koşunun `Idempotency-Key`'idir, aynı tetik tek koşu açar (CY2). Hata
metni DBOS'a yazılmaz.

Zamanlanmış iş akışı (`TASK_WORKFLOW`) sınıfsızdır: DBOS'un dinamik zamanlayıcısı satırı örneksiz kuyruğa koyar
(`config_name` yok). Örnek kurulurken onun işlevi bu örneğe bağlı bir kapanış olarak kaydolur (launch'tan önce).
"""
from __future__ import annotations

import logging
from datetime import datetime
from http import HTTPStatus
from typing import Any
from uuid import UUID

from dbos import DBOS, DBOSConfiguredInstance
from dbos._error import DBOSMaxStepRetriesExceeded

from hisar_core.durable import INSTANCE_NAME, RETRY_OUTBOX, RETRY_TASK
from hisar_core.errors import AppError
from hisar_core.json_values import is_object
from hisar_core.log import tenant_id_var
from modules.harness.contract import (
    ON_TENANT_TIMEZONE_CHANGED,
    TASK_ONCE_WORKFLOW,
    TASK_RESUME_WORKFLOW,
    TASK_WORKFLOW,
    TASKS_CLASS,
)
from modules.harness.services.task_fire import TaskFire

log = logging.getLogger("hisar.tasks")


@DBOS.dbos_class(class_name=TASKS_CLASS)
class TaskWorkflows(DBOSConfiguredInstance):
    """Bağlamada (apps.portal_api.main) `launch`'tan önce kurulur; görev tetikleyicisi kurucuda."""

    def __init__(self, fire: TaskFire) -> None:
        self._fire = fire
        super().__init__(INSTANCE_NAME)

        async def run_task(scheduled_at: datetime, context: Any) -> str:
            return await self.run_scheduled(context)

        DBOS.workflow(name=TASK_WORKFLOW)(run_task)

    @DBOS.step(name="_run")
    async def _run(self, tenant_id: str, task_id: str, level: str = "", event_id: str = "") -> str:
        tenant_id_var.set(tenant_id)
        try:
            return await self._fire.fire(UUID(tenant_id), UUID(task_id), int(level) if level.isdigit() else None,
                                         UUID(event_id) if event_id else None, DBOS.workflow_id)
        except AppError as exc:                     # asistan servisi yok, sınır doldu…: koşu açılmadı
            log.warning("task.fire_failed", extra={"error_code": exc.code})
            return "failed"

    @DBOS.workflow(name=TASK_ONCE_WORKFLOW)
    async def run_task_once(self, tenant_id: str, task_id: str, level: str, event_id: str) -> str:
        """Tek seferlik tetik (OT O2): "Uygula" (kademe 2) ya da gelen olay; zamanlamayla aynı adım."""
        return await self._run(tenant_id, task_id, level, event_id)

    async def run_scheduled(self, context: Any) -> str:
        """Zamanlanmış tetik (`TASK_WORKFLOW`): bağlam görev ve kurum kimliğini taşır."""
        ctx = context if is_object(context) else {}
        if not (ctx.get("tenant_id") and ctx.get("task_id")):
            return "invalid"
        return await self._run(str(ctx["tenant_id"]), str(ctx["task_id"]), str(ctx.get("level") or ""),
                               str(ctx.get("event_id") or ""))

    @DBOS.step(name="_resume", **RETRY_OUTBOX, should_retry=lambda exc: isinstance(exc, AppError))
    async def _resume(self, tenant_id: str, action_id: str) -> str:
        tenant_id_var.set(tenant_id)
        try:
            return await self._fire.resume(UUID(tenant_id), UUID(action_id))
        except AppError as exc:
            if exc.status >= HTTPStatus.INTERNAL_SERVER_ERROR or exc.status == HTTPStatus.TOO_MANY_REQUESTS:
                raise                                     # servis yok ya da dolu: DBOS yeniden dener
            log.info("task.resume_skipped", extra={"error_code": exc.code})        # karar verilmiş, süresi dolmuş…
            return "skipped"
        except Exception:                                 # ör. veritabanı bağlantısı koptu: o da yinelenir
            log.exception("task.resume_error")
            raise AppError("assistant_unavailable", 502, "Görev koşusu sürdürülemedi") from None

    @DBOS.workflow(name=TASK_RESUME_WORKFLOW)
    async def resume_task(self, tenant_id: str, action_id: str) -> str:
        """İkinci onay (KK-B, CY2 K6): iş kararla aynı işlemde kuyruğa girer. Denemeler tükenirse kart süresi dolana
        kadar bekler; görev sonraki tetikte yeniden çalışır."""
        try:
            return await self._resume(tenant_id, action_id)
        except DBOSMaxStepRetriesExceeded:
            log.warning("task.resume_gave_up", extra={"tenant_id": tenant_id})
            return "failed"

    @DBOS.step(name="_reschedule", **RETRY_TASK)
    async def _reschedule(self, tenant_id: str) -> int:
        return await self._fire.reschedule(UUID(tenant_id))

    @DBOS.workflow(name=ON_TENANT_TIMEZONE_CHANGED)
    async def on_tenant_timezone_changed(self, tenant_id: str) -> int:
        """Kurumun saat dilimi değişti (platform olayı, DZ3 A5): görevlerin cron kayıtları yeni dilimle."""
        return await self._reschedule(tenant_id)
