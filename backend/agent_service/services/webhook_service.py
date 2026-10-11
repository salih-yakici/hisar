"""Webhook bildirimi (ADR-048): çalıştırma durumu değişince kurumun adreslerine imzalı, içeriksiz POST.

Notifier istek / işçi içinde teslim kaydı açar ve kuyruğa atar (gönderim beklenmez). Deliverer işçide gönderir;
başarısızsa üstel geri çekilmeyle yeniden kuyruğa koyar (`webhook_retries`), son denemede de düşerse adresin art
arda hata sayacı artar, eşikte adres askıya alınır. Bildirim hatası çalıştırmayı hiçbir zaman bozmaz.
"""
from __future__ import annotations

import logging
from uuid import UUID

from agent_service.domain import webhook
from agent_service.ports import RunQueue, TenantLimits, Webhooks, WebhookSender
from hisar_core.errors import AppError
from hisar_core.limits import Limit

log = logging.getLogger("hisar.webhook")


class WebhookNotifier:
    def __init__(self, hooks: Webhooks, queue: RunQueue) -> None:
        self._hooks, self._queue = hooks, queue

    async def run_changed(self, tenant_id: UUID, run: dict) -> None:
        event = webhook.event_for(run.get("status", ""))
        if event is None:
            return
        try:
            for webhook_id in await self._hooks.subscribers(tenant_id, event):
                delivery = await self._hooks.add_delivery(tenant_id, webhook_id, event, webhook.payload(run, event))
                await self._queue.enqueue_webhook(tenant_id, delivery)
        except (AppError, OSError) as exc:      # bildirim çalıştırmayı bozmaz
            log.warning("webhook.enqueue_failed", extra={"error": type(exc).__name__})


class WebhookDeliverer:
    def __init__(self, hooks: Webhooks, queue: RunQueue, sender: WebhookSender, limits: TenantLimits) -> None:
        self._hooks, self._queue, self._sender, self._limits = hooks, queue, sender, limits

    async def deliver(self, tenant_id: UUID, delivery_id: UUID) -> str:
        d = await self._hooks.delivery(tenant_id, delivery_id)
        if d is None or d["status"] != "pending":
            return "skipped"
        if d["webhook_status"] != "active":
            await self._hooks.record(tenant_id, delivery_id, False, d["attempts"], "webhook_suspended", True,
                                     webhook.SUSPEND_AFTER)
            return "suspended"
        raw = webhook.body(d["payload"])
        attempt = d["attempts"] + 1
        ok, error = await self._sender.post(d["url"], raw, {
            "Content-Type": "application/json", "User-Agent": "Hisar-Webhook/1",
            "X-Hisar-Event": d["event"], "X-Hisar-Signature": webhook.sign(d["secret"], raw),
            "Idempotency-Key": str(d["payload"].get("id", delivery_id))})
        retries = await self._limits.get(tenant_id, Limit.WEBHOOK_RETRIES)
        final = ok or attempt >= retries
        suspended = await self._hooks.record(tenant_id, delivery_id, ok, attempt, error, final, webhook.SUSPEND_AFTER)
        log.info("webhook.delivery", extra={"ok": ok, "attempt": attempt, "event": d["event"],
                                            **({"error": error} if error else {})})
        if suspended:
            log.warning("webhook.suspended", extra={"webhook_id": str(d["webhook_id"])})
        if not final:
            await self._queue.enqueue_webhook(tenant_id, delivery_id, webhook.backoff_s(attempt))
        return "delivered" if ok else ("failed" if final else "retry")
