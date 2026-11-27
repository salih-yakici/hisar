"""Görüşme sonucu webhook'u gerçek Postgres ve DBOS istemcisiyle (ADR-100, ADR-048 eki; GS adım 2c): yalnızca bu olaya
abone adreslere teslim kaydı açılır, gövde içeriksizdir (yalnızca görüşme kimliği), olay iki kez işlenirse tek teslim
olur (kaynak anahtarlı tekil dizin, göç 0113); `run.*` teslimleri bugünkü gibi tekil değildir."""
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.portal_api.wiring.jobs import WORKFLOW_CLASSES
from hisar_core import durable
from hisar_core.db import tenant_session
from modules.harness.adapters.pg_webhooks import PgWebhooks
from modules.harness.services.webhook_service import WebhookNotifier
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.voice.contract import CallOutcomeRecorded


@pytest.fixture
def client(urls):
    c = durable.make_client(urls["app"], instances=WORKFLOW_CLASSES)
    yield c
    c.destroy()


async def _hook(sessions, tenant, events: list[str]) -> uuid.UUID:
    async with tenant_session(sessions, tenant) as s:
        return (await s.execute(text("""
            INSERT INTO tenant_webhooks (tenant_id, url, events, secret)
            VALUES (:t, 'https://kurum.test/hisar', CAST(:e AS text[]), 'whsec_x') RETURNING id"""),
            {"t": tenant, "e": events})).scalar_one()


async def _drop(sessions, tenant, *webhook_ids) -> None:
    """Açılan adresler silinir (teslimler FK CASCADE; kuyruktaki iş teslimi bulamayınca `skipped`)."""
    async with tenant_session(sessions, tenant) as s:
        await s.execute(text("DELETE FROM tenant_webhooks WHERE tenant_id = :t AND id = ANY(:ids)"),
                        {"t": tenant, "ids": list(webhook_ids)})


async def _deliveries(sessions, tenant, webhook_id):
    async with tenant_session(sessions, tenant) as s:
        return (await s.execute(text("""
            SELECT event, payload, source_key FROM webhook_deliveries WHERE tenant_id = :t AND webhook_id = :w"""),
            {"t": tenant, "w": webhook_id})).all()


async def test_call_outcome_is_delivered_once_without_content(app_engine, client, tenants):
    acme = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    subscribed = await _hook(sessions, acme, ["voice.call.outcome_recorded"])
    runs_only = await _hook(sessions, acme, ["run.completed"])
    notifier, call_id = WebhookNotifier(PgWebhooks(sessions, PgAuditLog, client)), str(uuid.uuid4())
    try:
        assert await notifier.call_outcome(acme, call_id) == 1
        assert await notifier.call_outcome(acme, call_id) == 0             # yeniden işlenen olay: ikinci teslim yok

        rows = await _deliveries(sessions, acme, subscribed)
        assert len(rows) == 1
        event, payload, source = rows[0]
        assert event == payload["type"] == "voice.call.outcome_recorded"            # dış ad
        assert source == f"{CallOutcomeRecorded.NAME}:{call_id}"                     # iç ad
        assert payload["data"] == {"call_id": call_id}                               # değer yok (§7.7)
        assert payload["id"].startswith("evt_")
        assert await _deliveries(sessions, acme, runs_only) == []                    # abone olmayana yok
    finally:                                     # oturum boyu kiracı: başka testlerin abone listesi kirlenmesin
        await _drop(sessions, acme, subscribed, runs_only)


async def test_run_deliveries_stay_non_unique(app_engine, client, tenants):
    acme = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    hook = await _hook(sessions, acme, ["run.completed"])
    hooks = PgWebhooks(sessions, PgAuditLog, client)
    try:
        first = await hooks.add_delivery(acme, hook, "run.completed", {"id": "evt_a"})
        second = await hooks.add_delivery(acme, hook, "run.completed", {"id": "evt_a"})
        assert first is not None and second is not None and first != second
    finally:
        await _drop(sessions, acme, hook)


async def test_migration_0113_round_trip(migrated, owner_engine, tenants):
    """Göç 0113 geri alınır ve yeniden kurulur: downgrade'de yalnızca ses olayına abone adres silinir, karışık adresin
    listesinden olay çıkar; upgrade yeniden tekil dizini ve CHECK'i kurar."""
    from tests.fixtures.db import _alembic
    acme = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(owner_engine, expire_on_commit=False)
    only = await _hook(sessions, acme, ["voice.call.outcome_recorded"])
    mixed = await _hook(sessions, acme, ["run.completed", "voice.call.outcome_recorded"])
    await owner_engine.dispose()
    try:
        _alembic(migrated, "downgrade", "0112")
        async with tenant_session(sessions, acme) as s:
            rows = dict((await s.execute(text("SELECT id, events FROM tenant_webhooks WHERE id IN (:a, :b)"),
                                         {"a": only, "b": mixed})).all())
        assert rows == {mixed: ["run.completed"]}
        await owner_engine.dispose()
    finally:
        _alembic(migrated, "upgrade", "head")
        async with tenant_session(sessions, acme) as s:
            await s.execute(text("DELETE FROM tenant_webhooks WHERE id IN (:a, :b)"), {"a": only, "b": mixed})
