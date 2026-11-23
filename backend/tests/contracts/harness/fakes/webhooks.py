"""harness sözleşme sahtesi: `FakeWebhooks` (paket: `tests/contracts/harness/fakes/__init__.py`)."""
from __future__ import annotations

from dataclasses import replace
from uuid import uuid4

from tests.contracts.core.fakes import now


class FakeWebhooks:
    """`WebhookSettings`: kiracıya süzülü (RLS gibi); başka kurumun ya da olmayan adrese silme / sır / etkinleştirme
    sessizce etkisiz (Postgres'te `WHERE tenant_id AND id`), teslim kaydı ise reddedilir (`LookupError`; Postgres'te
    bileşik FK hatası, sözleşmede hata türü tanımsız). Liste oluşturma sırasıyla, teslimler en yeni önce; adres
    silinince teslimleri de gider (FK CASCADE gibi)."""

    def __init__(self, world, tenant_id):
        self._w, self._t = world, tenant_id
        self._w.__dict__.setdefault("webhooks", {})
        self._w.__dict__.setdefault("webhook_deliveries", {})

    def _mine(self):
        return {i: w for i, (t, w) in self._w.webhooks.items() if t == self._t}

    async def list(self):
        return sorted(self._mine().values(), key=lambda w: w.created_at)

    async def get(self, webhook_id):
        return self._mine().get(webhook_id)

    async def create(self, url, events, secret, actor):
        from modules.harness.contract import Webhook
        w = Webhook(uuid4(), url, tuple(events), "active", 0, None, None, None, now())
        self._w.webhooks[w.id] = (self._t, w)
        self._w.__dict__.setdefault("webhook_secrets", {})[w.id] = secret
        return w.id

    async def delete(self, webhook_id):
        if webhook_id in self._mine():
            del self._w.webhooks[webhook_id]
            for d, (_t, w, _d, _p) in list(self._w.webhook_deliveries.items()):
                if w == webhook_id:
                    del self._w.webhook_deliveries[d]

    async def set_secret(self, webhook_id, secret):
        if webhook_id in self._mine():
            self._w.webhook_secrets[webhook_id] = secret

    async def activate(self, webhook_id):
        if webhook_id in self._mine():
            t, w = self._w.webhooks[webhook_id]
            self._w.webhooks[webhook_id] = (t, replace(w, status="active", failures=0))

    async def add_delivery(self, webhook_id, event, payload):
        from modules.harness.contract import Delivery
        if webhook_id not in self._mine():
            raise LookupError(webhook_id)
        d = Delivery(uuid4(), event, "pending", 0, None, now(), None)
        self._w.webhook_deliveries[d.id] = (self._t, webhook_id, d, payload)
        return d.id

    async def deliveries(self, webhook_id, limit):
        mine = [d for t, w, d, _ in reversed(self._w.webhook_deliveries.values()) if t == self._t and w == webhook_id]
        return sorted(mine, key=lambda d: d.created_at, reverse=True)[:limit]
