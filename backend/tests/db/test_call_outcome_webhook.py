"""Görüşme sonucu webhook'u gerçek Postgres ve DBOS istemcisiyle (ADR-100, ADR-048 eki; GS adım 2c): yalnızca bu olaya
abone adreslere teslim kaydı açılır, gövde içeriksizdir (yalnızca görüşme kimliği), olay iki kez işlenirse tek teslim
olur (kaynak anahtarlı tekil dizin, göç 0113); `run.*` teslimleri bugünkü gibi tekil değildir."""
import json
import uuid
from contextlib import asynccontextmanager

import pytest
from dbos import DBOS
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.portal_api.wiring.jobs import WORKFLOW_CLASSES
from hisar_core import durable
from hisar_core.config import get_settings
from hisar_core.db import tenant_session
from hisar_core.durable import DbosJobs
from hisar_core.headers import EVENT_HEADER
from hisar_core.jobs import Job, Queue
from hisar_core.limits import load_defaults
from hisar_core.processes import WEBHOOK_APP
from modules.harness.adapters.pg_webhooks import PgWebhooks
from modules.harness.contract import ON_CALL_OUTCOME, WEBHOOK_QUEUE
from modules.harness.services.webhook_service import WebhookDeliverer, WebhookNotifier
from modules.harness.workflows.webhook import WebhookWorkflows
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.adapters.pg_limits import PgTenantLimits
from modules.voice.contract import CallOutcomeRecorded
from tests.workflow_instances import fresh

DEFAULTS = load_defaults(get_settings().limits_file)


class _Sender:
    def __init__(self) -> None:
        self.sent: list[tuple[bytes, dict]] = []

    async def post(self, url, body, headers):
        self.sent.append((body, headers))
        return True, None

    async def aclose(self):
        pass


@asynccontextmanager
async def running(engine, *instances):
    await durable.launch(WEBHOOK_APP, engine, [Queue(WEBHOOK_QUEUE, worker_concurrency=2)], instances=instances)
    try:
        yield
    finally:
        await durable.shutdown()


async def _result(job_id: str):
    return await (await DBOS.retrieve_workflow_async(job_id)).get_result()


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
    """Tüketici iş akışı gerçek DBOS'ta (tek transaction, §8); olay iki kez işlenirse (farklı iş kimliği) tek teslim."""
    acme = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    subscribed = await _hook(sessions, acme, ["voice.call.outcome_recorded"])
    runs_only = await _hook(sessions, acme, ["run.completed"])
    call_id = str(uuid.uuid4())
    sender = _Sender()
    workflow = fresh(WebhookWorkflows, WebhookDeliverer(PgWebhooks(sessions, PgAuditLog), sender,
                                                        PgTenantLimits(sessions, DEFAULTS)), client)
    try:
        async with running(app_engine, workflow):
            for attempt in (1, 2):
                job = Job(WEBHOOK_APP, WEBHOOK_QUEUE, ON_CALL_OUTCOME, f"gs-{call_id}-{attempt}", (acme, call_id))
                async with tenant_session(sessions, acme) as s:
                    await DbosJobs(s, client).enqueue(job)
                assert await _result(job.job_id) == (1 if attempt == 1 else 0)  # ikinci işlemede teslim açılmaz
            async with tenant_session(sessions, acme) as s:
                did = (await s.execute(text("SELECT id FROM webhook_deliveries WHERE tenant_id = :t AND webhook_id = :w"),
                                       {"t": acme, "w": subscribed})).scalar_one()
            assert await _result(f"wh:{did}") == "delivered"            # teslim işi kayıtla aynı transaction'da
            assert len(sender.sent) == 1

        rows = await _deliveries(sessions, acme, subscribed)
        assert len(rows) == 1
        event, payload, source = rows[0]
        assert event == payload["type"] == "voice.call.outcome_recorded"            # dış ad
        assert source == f"{CallOutcomeRecorded.NAME}:{call_id}"                     # iç ad
        # Dış sözleşme (public-api-engineer onayı, docs/denetim/2026-11-27-gs-dis-sozlesme-webhook.md): zarf, kimlik
        assert set(payload) == {"id", "type", "created", "data"}
        assert payload["data"] == {"call_id": call_id}                               # değer yok (§7.7)
        expected = uuid.uuid5(uuid.NAMESPACE_URL, f"hisar:voice.call.outcome_recorded:{source}").hex
        assert payload["id"] == f"evt_{expected}"                                    # her işlemede aynı
        body, headers = sender.sent[-1]
        assert json.loads(body) == payload
        assert headers["Idempotency-Key"] == payload["id"]
        assert headers[EVENT_HEADER] == "voice.call.outcome_recorded"
        assert await _deliveries(sessions, acme, runs_only) == []                    # abone olmayana yok
    finally:                                     # oturum boyu kiracı: başka testlerin abone listesi kirlenmesin
        await _drop(sessions, acme, subscribed, runs_only)


async def test_run_state_is_delivered_once_but_each_approval_is_its_own_event(app_engine, client, tenants):
    """CY2 K3: kurtarılan iş aynı durumu yeniden bildirirse ikinci teslim açılmaz; aynı koşunun sonraki onayı ve
    bitişi ayrı olaydır. Kaynaksız teslim (portaldaki deneme) tekil değildir."""
    acme = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    hook = await _hook(sessions, acme, ["run.failed", "run.requires_action"])
    hooks = PgWebhooks(sessions, PgAuditLog, client)
    run = {"id": str(uuid.uuid4()), "model": "assistant:a", "required_action": None, "error": None}
    waiting = [run | {"status": "requires_action", "required_action": {"action": {"id": a, "tool": "t"}}}
               for a in ("a1", "a2")]
    try:
        for state in (waiting[0], waiting[0], waiting[1], run | {"status": "failed"}, run | {"status": "failed"}):
            await WebhookNotifier(hooks).run_changed(acme, state)
        sources = [source for _, _, source in await _deliveries(sessions, acme, hook)]
        assert sorted(sources) == [f"run:{run['id']}:failed:", f"run:{run['id']}:requires_action:a1",
                                   f"run:{run['id']}:requires_action:a2"]
        first, second = [await hooks.add_delivery(acme, hook, "run.failed", {"id": "evt_a"}) for _ in range(2)]
        assert first is not None and second is not None and first != second
    finally:
        await _drop(sessions, acme, hook)


async def test_migration_0113_round_trip(migrated, owner_engine, tenants):
    """Göç 0113 geri alınır ve yeniden kurulur: downgrade'de yalnızca ses olayına abone adres silinir, karışık adresin
    listesinden olay çıkar; upgrade yeniden tekil dizini ve CHECK'i kurar."""
    from tests.fixtures.db import _alembic, restore_head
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
        await restore_head(migrated, sessions, tenants)
        async with tenant_session(sessions, acme) as s:
            await s.execute(text("DELETE FROM tenant_webhooks WHERE id IN (:a, :b)"), {"a": only, "b": mixed})


async def test_locked_subscribers_cannot_be_deleted_mid_transaction(app_engine, tenants):
    """Tüketici abone adresleri `FOR KEY SHARE` ile okur: seçimden sonra adres silinemez (silme bekler), teslim kaydı
    yabancı anahtar hatasına düşüp öteki abonelerin teslimini de geri almaz (2c inceleme YÜKSEK 1)."""
    from sqlalchemy.exc import DBAPIError

    from modules.harness.adapters.pg_webhooks import lock_subscribers
    acme = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    hook = await _hook(sessions, acme, ["voice.call.outcome_recorded"])
    try:
        async with tenant_session(sessions, acme) as reader:
            assert hook in await lock_subscribers(reader, acme, "voice.call.outcome_recorded")
            with pytest.raises(DBAPIError):                   # silme kilidi bekler; kısa sürede vazgeçer
                async with tenant_session(sessions, acme) as deleter:
                    await deleter.execute(text("SET LOCAL lock_timeout = '200ms'"))
                    await deleter.execute(text("DELETE FROM tenant_webhooks WHERE tenant_id = :t AND id = :w"),
                                          {"t": acme, "w": hook})
    finally:
        await _drop(sessions, acme, hook)

