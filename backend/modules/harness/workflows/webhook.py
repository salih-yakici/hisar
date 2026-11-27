"""Webhook teslim iş akışı (ADR-048; H17): webhook-worker'da, `harness.webhook` kuyruğu. Görüşme sonucu olayının
tüketicisi de burada (ADR-100): abone adreslere teslim kaydı açar, teslimi aynı kuyruk yapar.

Her deneme bir adım (gönder + sonucu yaz). Tekrar gerekiyorsa bekleme DBOS'un dayanıklı uykusuyla: işçi yeniden
başlasa da takvim korunur. Gövde, adres ve sır DBOS'a girmez; adımın sonucu yalnızca (durum, bekleme). Beklenmeyen
hata adımda yakalanır, teslim bir sonraki denemede yeniden denenir.

Görüşme sonucu tüketicisi tek DBOS transaction'ıdır (§8): abone listesi, teslim kayıtları (kaynak anahtarıyla tekil) ve
teslim işlerinin kuyruklanması kiracı bağlamında birlikte; adım sonucu yalnızca açılan teslim sayısı.
"""
from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from dbos import DBOS, DBOSConfiguredInstance

from hisar_core.durable import INSTANCE_NAME, DbosJobs, JobsClient, datasource
from modules.harness.adapters.pg_webhooks import insert_delivery, subscriber_ids
from modules.harness.contract import ON_CALL_OUTCOME, WEBHOOK_CLASS, WEBHOOK_WORKFLOW
from modules.harness.domain import webhook_delivery as webhook
from modules.harness.domain.webhook import CALL_OUTCOME_EVENT
from modules.harness.services.webhook_service import WebhookDeliverer

log = logging.getLogger("hisar.webhook")
ERROR_RETRY_S, MAX_ERRORS = 60, 10         # beklenmeyen hata kalıcıysa iş sonsuza dek dönmez
_jobs: dict[str, JobsClient] = {}           # teslim işini kuyruğa koyan istemci (süreç kurar, `WebhookWorkflows`)


@datasource.transaction
async def _open_call_outcome(tenant_id: str, call_id: str) -> int:
    """`voice.call_outcome_recorded` (ADR-100): abone adreslere içeriksiz teslim kaydı ve teslim işi, tek transaction.
    Olay yeniden işlenirse tekil dizin ikinci kaydı engeller (0 döner)."""
    s, tenant = datasource.session(), UUID(tenant_id)
    source = webhook.call_outcome_source(call_id)
    payload = webhook.source_payload(CALL_OUTCOME_EVENT, source, {"call_id": call_id})
    client = _jobs.get("client")
    if client is None:
        raise RuntimeError("webhook-worker: teslim işi istemcisi kurulmadı (WebhookWorkflows)")
    jobs = DbosJobs(s, client)
    opened = 0
    for webhook_id in await subscriber_ids(s, tenant, CALL_OUTCOME_EVENT, lock=True):
        if await insert_delivery(s, jobs, tenant, webhook_id, CALL_OUTCOME_EVENT, payload, source) is not None:
            opened += 1
    return opened


@DBOS.dbos_class(class_name=WEBHOOK_CLASS)
class WebhookWorkflows(DBOSConfiguredInstance):
    """Bağlamada (apps.agent_service.webhook_worker) `launch`'tan önce kurulur; teslim servisi ve teslim işini kuyruğa
    koyan istemci kurucuda."""

    def __init__(self, deliverer: WebhookDeliverer, jobs: JobsClient) -> None:
        self._deliverer = deliverer
        _jobs["client"] = jobs
        super().__init__(INSTANCE_NAME)

    @DBOS.workflow(name=ON_CALL_OUTCOME)
    async def on_call_outcome(self, tenant_id: str, call_id: str) -> int:
        return await _open_call_outcome(tenant_id, call_id)

    @DBOS.step(name="_attempt")
    async def _attempt(self, tenant_id: str, delivery_id: str) -> list[Any]:
        try:
            status, wait_s = await self._deliverer.deliver(UUID(tenant_id), UUID(delivery_id))
        except Exception:
            log.exception("webhook.error", extra={"delivery_id": delivery_id})
            return ["error", ERROR_RETRY_S]
        return [status, wait_s]

    @DBOS.workflow(name=WEBHOOK_WORKFLOW)
    async def deliver_webhook(self, tenant_id: str, delivery_id: str) -> str:
        errors = 0
        while True:
            status, wait_s = await self._attempt(tenant_id, delivery_id)
            errors = errors + 1 if status == "error" else 0
            if status not in ("retry", "error") or errors >= MAX_ERRORS:
                return status
            await DBOS.sleep_async(wait_s)
