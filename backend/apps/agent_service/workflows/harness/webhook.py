"""Webhook teslim iş akışı (ADR-048; H17): webhook-worker'da, `webhook` kuyruğu.

Her deneme bir adım (gönder + sonucu yaz). Tekrar gerekiyorsa bekleme DBOS'un dayanıklı uykusuyla: işçi yeniden
başlasa da takvim korunur. Gövde, adres ve sır DBOS'a girmez; adımın sonucu yalnızca (durum, bekleme). Beklenmeyen
hata adımda yakalanır, teslim bir sonraki denemede yeniden denenir.
"""
from __future__ import annotations

import logging
from uuid import UUID

from dbos import DBOS

from apps.agent_service.services.webhook_service import WebhookDeliverer
from modules.harness.contract import WEBHOOK_WORKFLOW

log = logging.getLogger("hisar.webhook")
_deliverer: WebhookDeliverer | None = None
ERROR_RETRY_S, MAX_ERRORS = 60, 10         # beklenmeyen hata kalıcıysa iş sonsuza dek dönmez


def bind(deliverer: WebhookDeliverer) -> None:
    """Süreç açılışında bağlanır (apps.agent_service.webhook_worker)."""
    global _deliverer
    _deliverer = deliverer


@DBOS.step()
async def _attempt(tenant_id: str, delivery_id: str) -> list:
    if _deliverer is None:
        raise RuntimeError("webhook iş akışı bağlanmadı (apps.agent_service.webhook_worker)")
    try:
        status, wait_s = await _deliverer.deliver(UUID(tenant_id), UUID(delivery_id))
    except Exception:  # noqa: BLE001 — hata metni DBOS'a yazılmaz (§2); kayıt pending kalır, sonra yeniden
        log.exception("webhook.error", extra={"delivery_id": delivery_id})
        return ["error", ERROR_RETRY_S]
    return [status, wait_s]


@DBOS.workflow(name=WEBHOOK_WORKFLOW)
async def deliver_webhook(tenant_id: str, delivery_id: str) -> str:
    errors = 0
    while True:
        status, wait_s = await _attempt(tenant_id, delivery_id)
        errors = errors + 1 if status == "error" else 0
        if status not in ("retry", "error") or errors >= MAX_ERRORS:
            return status
        await DBOS.sleep_async(wait_s)
