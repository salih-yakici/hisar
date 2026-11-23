"""harness `WebhookSettings` (ANAYASA §9 sözleşme testi; göç 0041, ADR-048; DZ3 A1). Aynı testler sahte kapsama
(`FakeWebhooks`) ve Postgres'e (`PgWebhookRepository`, `uow.webhooks`; RLS).

Kullanıcı tarafı — portalın webhook ayarı (`WebhooksService`: ekle, sil, sırrı yenile, askıdan çıkar, deneme teslimi)
şuna dayanır:
- yeni adres `active`, hata sayısı 0, son durum boş; olaylar verildiği sırayla; liste oluşturma sırasıyla;
- başka kurumun adresi yokmuş gibi: okuma None / boş liste, silme / sır / etkinleştirme sessizce etkisiz (servis önce
  `get` ile 404 verir);
- etkinleştirme askıdaki adresi `active`'e döndürür, hata sayısını sıfırlar;
- başka kurumun ya da olmayan adrese teslim kaydı reddedilir, satır yazılmaz (hata türü sözleşmede tanımsız: sahte
  `LookupError`, Postgres bileşik FK `IntegrityError`; çağıran kimliği kendi kurumunun listesinden alır);
- teslim `pending`, deneme 0; teslim listesi yalnızca o adresin, en yeni önce, en çok `limit`; adres silinince
  teslimleri de gider;
- deneme teslimi kayıtla aynı işlemde kuyruğa girer (`harness.deliver_webhook`), askıdaki adres `webhook_suspended`
  409; başka kurumun adresi `not_found` 404.
"""
from __future__ import annotations

from dataclasses import replace
from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError

from hisar_core.errors import AppError
from modules.harness.contract import WEBHOOK_WORKFLOW, WebhookSettings
from modules.harness.services.webhooks import WebhooksService
from tests.contracts.harness.support import sql, tables


async def _create(side, tenant, url, events=("run.completed",)):
    async with tables(side, tenant) as t:                  # ayrı işlemler: oluşturma zamanları sıralı
        return await t.webhooks.create(url, events, "whsec_ilk", "kc-acme")


async def _suspend(side, tenant, webhook_id) -> None:
    """Teslim işçisinin askıya alması (sözleşme dışı yazım): iki tarafta aynı son durum."""
    if side.fake:
        t, w = side.world.webhooks[webhook_id]
        side.world.webhooks[webhook_id] = (t, replace(w, status="suspended", failures=3))
        return
    await sql(side, tenant, "UPDATE tenant_webhooks SET status = 'suspended', failures = 3 "
                            "WHERE tenant_id = :t AND id = :i", i=webhook_id)


async def _cleanup(side, tenant, *ids) -> None:
    async with tables(side, tenant) as t:
        for i in ids:
            await t.webhooks.delete(i)


async def test_webhook_settings(scope):
    url = f"https://hook-{uuid4().hex[:8]}.test/h"
    first = await _create(scope, scope.acme, url + "1")
    second = await _create(scope, scope.acme, url + "2", ("run.failed", "run.requires_action"))
    try:
        async with tables(scope, scope.acme) as t:
            hooks: WebhookSettings = t.webhooks
            assert [w.id for w in await hooks.list() if w.id in (first, second)] == [first, second]
            got, other = await hooks.get(first), await hooks.get(second)
        assert (got.url, got.events, got.status, got.failures, got.last_status, got.last_error, got.last_at) == (
            url + "1", ("run.completed",), "active", 0, None, None, None)
        assert other.events == ("run.failed", "run.requires_action") and got.created_at.tzinfo is not None

        async with tables(scope, scope.globex) as t:       # başka kurum: görünmez, yazımı etkisiz
            assert await t.webhooks.get(first) is None
            assert first not in {w.id for w in await t.webhooks.list()}
            await t.webhooks.delete(first)
            await t.webhooks.set_secret(first, "whsec_sizdir")
            await t.webhooks.activate(first)
            assert await t.webhooks.deliveries(first, 10) == []
            assert await t.webhooks.get(uuid4()) is None
        rejected = LookupError if scope.fake else IntegrityError
        for target in (first, uuid4()):                    # başka kurumun / olmayan adrese teslim reddedilir
            with pytest.raises(rejected):
                async with tables(scope, scope.globex) as t:
                    await t.webhooks.add_delivery(target, "run.completed", {"id": "evt_0"})
        for tenant in (scope.globex, scope.acme):          # yeni işlemde: satır yazılmadı
            async with tables(scope, tenant) as t:
                assert await t.webhooks.deliveries(first, 10) == []
        await _suspend(scope, scope.acme, first)
        async with tables(scope, scope.globex) as t:
            await t.webhooks.activate(first)
        async with tables(scope, scope.acme) as t:
            assert ((w := await t.webhooks.get(first)).status, w.failures) == ("suspended", 3)
            await t.webhooks.set_secret(first, "whsec_yeni")
            await t.webhooks.activate(first)
            assert ((w := await t.webhooks.get(first)).status, w.failures) == ("active", 0)

        deliveries = []
        for hook, event in ((first, "run.completed"), (first, "run.failed"), (second, "run.failed")):
            async with tables(scope, scope.acme) as t:
                deliveries.append(await t.webhooks.add_delivery(hook, event, {"id": "evt_1", "ğ": "ü"}))
        async with tables(scope, scope.acme) as t:
            listed = await t.webhooks.deliveries(first, 10)
            assert [d.id for d in listed] == [deliveries[1], deliveries[0]]          # en yeni önce
            assert [d.id for d in await t.webhooks.deliveries(first, 1)] == [deliveries[1]]
            assert [d.id for d in await t.webhooks.deliveries(second, 10)] == [deliveries[2]]
        d = listed[1]
        assert (d.event, d.status, d.attempts, d.last_error, d.delivered_at) == ("run.completed", "pending", 0,
                                                                                None, None)
        assert d.created_at.tzinfo is not None

        async with tables(scope, scope.acme) as t:         # silme: adres ve teslimleri gider
            await t.webhooks.delete(first)
            await t.webhooks.delete(uuid4())
        async with tables(scope, scope.acme) as t:
            assert await t.webhooks.get(first) is None and await t.webhooks.deliveries(first, 10) == []
            assert [w.id for w in await t.webhooks.list() if w.id in (first, second)] == [second]
    finally:
        await _cleanup(scope, scope.acme, first, second)


async def test_webhooks_service_on_both_sides(scope):
    """Kullanıcı tarafı: gerçek servis iki kapsamda (sahte depo ↔ Postgres) aynı sonucu verir."""
    svc = WebhooksService(scope.scope, dev_hosts=frozenset({"hook.test"}))
    owner, stranger = scope.actor(), scope.actor(scope.globex)
    made, secret = await svc.create(owner, "https://hook.test/alici", ["run.completed"])
    try:
        assert secret and made.status == "active" and made.events == ("run.completed",)
        assert made.id in {w.id for w in await svc.list(owner)}
        assert made.id not in {w.id for w in await svc.list(stranger)}
        for call in (svc.activate(stranger, made.id), svc.deliveries(stranger, made.id), svc.test(stranger, made.id),
                     svc.rotate(stranger, made.id), svc.delete(stranger, made.id)):
            with pytest.raises(AppError) as e:
                await call
            assert (e.value.code, e.value.status) == ("not_found", 404)

        delivery = await svc.test(owner, made.id)
        assert (delivery.event, delivery.status) == ("run.completed", "pending")
        assert tuple(map(str, scope.queued(WEBHOOK_WORKFLOW)[-1])) == (str(scope.acme), str(delivery.id))
        assert [d.id for d in await svc.deliveries(owner, made.id)] == [delivery.id]
        assert await svc.rotate(owner, made.id) != secret

        await _suspend(scope, scope.acme, made.id)
        with pytest.raises(AppError) as e:
            await svc.test(owner, made.id)
        assert (e.value.code, e.value.status) == ("webhook_suspended", 409)
        assert (await svc.activate(owner, made.id)).status == "active"
        await svc.delete(owner, made.id)
        assert made.id not in {w.id for w in await svc.list(owner)}
    finally:
        await _cleanup(scope, scope.acme, made.id)
