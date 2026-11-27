"""Webhook bildirimi (ADR-048): çalıştırma durumu değişince kurumun adreslerine imzalı, içeriksiz POST.

Notifier istek / işçi içinde teslim kaydını açar; teslim işi kayıtla aynı transaction'da kuyruğa girer (DBOS, H17;
gönderim beklenmez). Deliverer webhook-worker'daki iş akışının adımıdır: bir deneme yapar, sonucu yazar ve tekrar
gerekiyorsa bekleme süresini döner (`webhook_retries`, üstel geri çekilme; beklemeyi iş akışı dayanıklı uykuyla
yapar). Son denemede de düşerse adresin art arda hata sayacı artar, eşikte adres askıya alınır. Bildirim hatası
çalıştırmayı hiçbir zaman bozmaz.
"""
from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from hisar_core.crypto import PREFIX as CRYPTO_PREFIX
from hisar_core.crypto import Crypto, CryptoError
from hisar_core.errors import AppError
from hisar_core.headers import EVENT_HEADER, SIGNATURE_HEADER
from hisar_core.limits import Limit
from modules.harness.domain import webhook_delivery as webhook
from modules.harness.domain.webhook import CALL_OUTCOME_EVENT, secret_context
from modules.harness.ports import TenantLimits, Webhooks, WebhookSender

log = logging.getLogger("hisar.webhook")


class WebhookNotifier:
    def __init__(self, hooks: Webhooks) -> None:
        self._hooks = hooks

    async def run_changed(self, tenant_id: UUID, run: dict[str, Any], run_webhook: UUID | None = None) -> None:
        """`run_webhook`: koşu başına webhook (H20 adım 8d) — aboneliği olmasa da bu koşunun olaylarını alır."""
        event = webhook.event_for(run.get("status", ""))
        if event is None:
            return
        try:
            targets = await self._hooks.subscribers(tenant_id, event)
            if run_webhook is not None and run_webhook not in targets:
                targets = [*targets, run_webhook]
            for webhook_id in targets:
                await self._hooks.add_delivery(tenant_id, webhook_id, event, webhook.payload(run, event))
        except (AppError, OSError) as exc:      # bildirim çalıştırmayı bozmaz
            log.warning("webhook.enqueue_failed", extra={"error": type(exc).__name__})


    async def call_outcome(self, tenant_id: UUID, call_id: str) -> int:
        """`voice.call_outcome_recorded` tüketicisi (ADR-100): kurumun abone adreslerine içeriksiz teslim (yalnızca
        görüşme kimliği; değerler `/v1/audio/calls/{id}/outcome`). Tekil: aynı görüşme aynı adrese bir kez. Yeni açılan
        teslim sayısı döner. Hata olaya geri döner (iş akışı yeniden dener; teslim tekil olduğu için çift olmaz)."""
        event = CALL_OUTCOME_EVENT
        source = webhook.call_outcome_source(call_id)
        payload = webhook.source_payload(event, source, {"call_id": call_id})
        opened = 0
        for webhook_id in await self._hooks.subscribers(tenant_id, event):
            if await self._hooks.add_delivery(tenant_id, webhook_id, event, payload, source) is not None:
                opened += 1
        return opened


class WebhookDeliverer:
    def __init__(self, hooks: Webhooks, sender: WebhookSender, limits: TenantLimits,
                 crypto: Crypto | None = None) -> None:
        self._hooks, self._sender, self._limits, self._crypto = hooks, sender, limits, crypto

    async def _secret(self, stored: str, webhook_id: object) -> str:
        """Şifreli sır kasada çözülür (SG F1.7); düz metin eski kayıt (make crypto-rewrap şifreler)."""
        if stored.startswith(CRYPTO_PREFIX):
            if self._crypto is None:
                raise CryptoError("webhook sırrı şifreli ama kasa yok")
            return await self._crypto.open(stored, secret_context(webhook_id))
        return stored

    async def deliver(self, tenant_id: UUID, delivery_id: UUID) -> tuple[str, int]:
        """Tek deneme → (sonuç, tekrar için bekleme sn; tekrar yoksa 0)."""
        d = await self._hooks.delivery(tenant_id, delivery_id)
        if d is None or d["status"] != "pending":
            return "skipped", 0
        if d["webhook_status"] != "active":
            await self._hooks.record(tenant_id, delivery_id, ok=False, attempts=d["attempts"],
                                     error="webhook_suspended", final=True,
                                     suspend_after=webhook.SUSPEND_AFTER)
            return "suspended", 0
        raw = webhook.body(d["payload"])
        attempt = d["attempts"] + 1
        ok, error = await self._sender.post(d["url"], raw, {
            "Content-Type": "application/json", "User-Agent": "Hisar-Webhook/1",
            EVENT_HEADER: d["event"],
            SIGNATURE_HEADER: webhook.sign(await self._secret(d["secret"], d["webhook_id"]), raw),
            "Idempotency-Key": str(d["payload"].get("id", delivery_id))})
        retries = await self._limits.get(tenant_id, Limit.WEBHOOK_RETRIES)
        final = ok or attempt >= retries
        suspended = await self._hooks.record(tenant_id, delivery_id, ok=ok, attempts=attempt, error=error,
                                             final=final, suspend_after=webhook.SUSPEND_AFTER)
        log.info("webhook.delivery", extra={"ok": ok, "attempt": attempt, "event": d["event"],
                                            **({"error": error} if error else {})})
        if suspended:
            log.warning("webhook.suspended", extra={"webhook_id": str(d["webhook_id"])})
        if not final:
            return "retry", webhook.backoff_s(attempt)
        return ("delivered" if ok else "failed"), 0

    async def aclose(self) -> None:
        await self._sender.aclose()
