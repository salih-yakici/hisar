"""Webhook ayarı (ADR-048, owner/admin): /tenants/me/webhooks. Teslim agent-service işçisinde."""
from uuid import UUID

from fastapi import APIRouter, Depends, Response

from apps.portal_api.api.harness.schemas import (
    WebhookCreatedOut,
    WebhookDeliveryOut,
    WebhookIn,
    WebhookOut,
    WebhookSecretOut,
)
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.wiring.harness import get_webhooks_service
from hisar_core.identity import Principal
from modules.harness.domain.webhook import Delivery, Webhook
from modules.harness.services.webhooks import WebhooksService

router = APIRouter(prefix="/tenants/me/webhooks")


def _out(w: Webhook) -> WebhookOut:
    return WebhookOut(id=w.id, url=w.url, events=list(w.events), status=w.status, failures=w.failures,
                      last_status=w.last_status, last_error=w.last_error, last_at=w.last_at, created_at=w.created_at)


def _delivery(d: Delivery) -> WebhookDeliveryOut:
    return WebhookDeliveryOut(id=d.id, event=d.event, status=d.status, attempts=d.attempts, last_error=d.last_error,
                              created_at=d.created_at, delivered_at=d.delivered_at)


@router.get("", response_model=list[WebhookOut])
async def list_webhooks(principal: Principal = Depends(current_principal),
                        svc: WebhooksService = Depends(get_webhooks_service)):
    return [_out(w) for w in await svc.list(principal)]


@router.post("", response_model=WebhookCreatedOut, status_code=201)
async def create(body: WebhookIn, principal: Principal = Depends(current_principal),
                 svc: WebhooksService = Depends(get_webhooks_service)):
    """İmza sırrı yalnızca bu yanıtta döner (sonra yalnızca yenilenebilir)."""
    webhook, secret = await svc.create(principal, body.url, list(body.events))
    return WebhookCreatedOut(**_out(webhook).model_dump(), secret=secret)


@router.delete("/{webhook_id}", status_code=204)
async def delete(webhook_id: UUID, principal: Principal = Depends(current_principal),
                 svc: WebhooksService = Depends(get_webhooks_service)):
    await svc.delete(principal, webhook_id)
    return Response(status_code=204)


@router.post("/{webhook_id}/rotate", response_model=WebhookSecretOut)
async def rotate(webhook_id: UUID, principal: Principal = Depends(current_principal),
                 svc: WebhooksService = Depends(get_webhooks_service)):
    return WebhookSecretOut(secret=await svc.rotate(principal, webhook_id))


@router.post("/{webhook_id}/activate", response_model=WebhookOut)
async def activate(webhook_id: UUID, principal: Principal = Depends(current_principal),
                   svc: WebhooksService = Depends(get_webhooks_service)):
    return _out(await svc.activate(principal, webhook_id))


@router.post("/{webhook_id}/test", response_model=WebhookDeliveryOut, status_code=202)
async def test(webhook_id: UUID, principal: Principal = Depends(current_principal),
               svc: WebhooksService = Depends(get_webhooks_service)):
    return _delivery(await svc.test(principal, webhook_id))


@router.get("/{webhook_id}/deliveries", response_model=list[WebhookDeliveryOut])
async def deliveries(webhook_id: UUID, principal: Principal = Depends(current_principal),
                     svc: WebhooksService = Depends(get_webhooks_service)):
    return [_delivery(d) for d in await svc.deliveries(principal, webhook_id)]
