"""Kurumun webhook ayarı (ADR-048, owner/admin): adres ekle / sil, sırrı yenile, askıdan çıkar, deneme gönder.

İmza sırrı yalnızca oluşturma ve yenilemede bir kez döner. Teslim agent-service'in webhook işçisinde (DBOS,
`harness.webhook` kuyruğu; iş kayıtla aynı transaction'da kuyruğa girer); deneme olayı aynı yoldan gider. Denetim
kaydında adres ve olay sayısı, sır asla.
"""
from __future__ import annotations

import time
import uuid
from uuid import UUID

from hisar_core.crypto import Crypto
from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from hisar_core.urls import clean_url
from modules.harness.contract import Delivery, Webhook, WebhookStatus, webhook_job
from modules.harness.domain.webhook import (
    TEST_DATA,
    URL_POLICY,
    clean_events,
    new_secret,
    secret_context,
    trial_event,
)
from modules.harness.ports import HarnessScope

DELIVERY_HISTORY = 20


class WebhooksService:
    def __init__(self, scope: HarnessScope, dev_hosts: frozenset[str] = frozenset(),
                 crypto: Crypto | None = None) -> None:
        """`crypto`: imza sırrı satırda şifreli (SG F1.7, B8; bağlam webhook kimliği); kasasız kurulumda düz."""
        self._scope, self._dev_hosts, self._crypto = scope, dev_hosts, crypto

    async def _stored(self, webhook_id: UUID, secret: str) -> str:
        return await self._crypto.seal(secret, secret_context(webhook_id)) if self._crypto else secret

    async def list(self, actor: Principal) -> list[Webhook]:
        actor.require(Perm.WEBHOOKS_VIEW)
        async with self._scope(actor.tenant_id) as uow:
            return await uow.webhooks.list()

    async def create(self, actor: Principal, url: str, events: list[str]) -> tuple[Webhook, str]:
        actor.require(Perm.WEBHOOKS_MANAGE)
        url, chosen, secret = clean_url(url, self._dev_hosts, URL_POLICY), clean_events(events), new_secret()
        async with self._scope(actor.tenant_id) as uow:
            if len(await uow.webhooks.list()) >= (await uow.effective_limits())[Limit.WEBHOOKS_PER_TENANT]:
                raise AppError("webhook_limit_reached", 409, "Webhook adresi sınırı doldu")
            webhook_id = await uow.webhooks.create(url, chosen, "", actor.subject)
            await uow.webhooks.set_secret(webhook_id, await self._stored(webhook_id, secret))
            await uow.audit.append("webhook.created", resource=str(webhook_id), actor_type="user",
                                   detail={"by": actor.subject, "host": url.split("/")[2], "events": len(chosen)})
            created = await uow.webhooks.get(webhook_id)
        assert created is not None
        return created, secret

    async def delete(self, actor: Principal, webhook_id: UUID) -> None:
        actor.require(Perm.WEBHOOKS_MANAGE)
        async with self._scope(actor.tenant_id) as uow:
            _found(await uow.webhooks.get(webhook_id))
            await uow.webhooks.delete(webhook_id)
            await uow.audit.append("webhook.deleted", resource=str(webhook_id), actor_type="user",
                                   detail={"by": actor.subject})

    async def rotate(self, actor: Principal, webhook_id: UUID) -> str:
        actor.require(Perm.WEBHOOKS_MANAGE)
        secret = new_secret()
        async with self._scope(actor.tenant_id) as uow:
            _found(await uow.webhooks.get(webhook_id))
            await uow.webhooks.set_secret(webhook_id, await self._stored(webhook_id, secret))
            await uow.audit.append("webhook.secret_rotated", resource=str(webhook_id), actor_type="user",
                                   detail={"by": actor.subject})
        return secret

    async def activate(self, actor: Principal, webhook_id: UUID) -> Webhook:
        actor.require(Perm.WEBHOOKS_MANAGE)
        async with self._scope(actor.tenant_id) as uow:
            _found(await uow.webhooks.get(webhook_id))
            await uow.webhooks.activate(webhook_id)
            await uow.audit.append("webhook.activated", resource=str(webhook_id), actor_type="user",
                                   detail={"by": actor.subject})
            return _found(await uow.webhooks.get(webhook_id))

    async def test(self, actor: Principal, webhook_id: UUID) -> Delivery:
        """Deneme olayı: adresin abone olduğu ilk olay, sahte kimlikle (K9, GS) — müşteri imzayı ve alıcısını dener;
        abone olmadığı olayı almaz."""
        actor.require(Perm.WEBHOOKS_MANAGE)
        async with self._scope(actor.tenant_id) as uow:
            webhook = _found(await uow.webhooks.get(webhook_id))
            if webhook.status != WebhookStatus.ACTIVE:
                raise AppError("webhook_suspended", 409, "Adres askıda; önce etkinleştir")
            event = trial_event(webhook.events)
            payload = {"id": f"evt_{uuid.uuid4().hex}", "type": event, "created": int(time.time()),
                       "data": dict(TEST_DATA[event])}
            delivery_id = await uow.webhooks.add_delivery(webhook_id, event, payload)
            await uow.jobs.enqueue(webhook_job(actor.tenant_id, delivery_id))   # kayıtla aynı transaction (H17)
        async with self._scope(actor.tenant_id) as uow:
            return next(d for d in await uow.webhooks.deliveries(webhook_id, DELIVERY_HISTORY) if d.id == delivery_id)

    async def deliveries(self, actor: Principal, webhook_id: UUID) -> list[Delivery]:
        actor.require(Perm.WEBHOOKS_VIEW)
        async with self._scope(actor.tenant_id) as uow:
            _found(await uow.webhooks.get(webhook_id))
            return await uow.webhooks.deliveries(webhook_id, DELIVERY_HISTORY)


def _found(webhook: Webhook | None) -> Webhook:
    if webhook is None:
        raise AppError("not_found", 404, "Webhook bulunamadı")
    return webhook
