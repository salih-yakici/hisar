"""Görüşme sonucu gerçek Postgres'te (ADR-100, GS adım 2d; göç 0114): analiz, sonuç belgesi ve
`voice.call_outcome_recorded` olayı tek transaction'da; yeniden denemede (analiz zaten kapalı) ikinci belge ve olay
yok; belge kendi kurumunda (RLS + FORCE), hisar_ro okuyamaz; saklama süresi dolan belge silinir; göç geri alınıp yeniden
kurulur. Zincir: voice-worker olayı yayınlar → harness tüketicisi abone adrese içeriksiz teslim kaydı açar."""
import uuid
from contextlib import asynccontextmanager

import pytest
from dbos import DBOS
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.voice_service.dependencies import CALL_EVENT_SUBSCRIPTIONS, WORKFLOW_CLASSES
from hisar_core import durable
from hisar_core.config import get_settings
from hisar_core.db import make_engine, tenant_session
from hisar_core.durable import DbosJobs
from hisar_core.jobs import JobEvents, Queue
from hisar_core.limits import load_defaults
from hisar_core.processes import WEBHOOK_APP
from modules.harness.adapters.pg_webhooks import PgWebhooks
from modules.harness.contract import ON_CALL_OUTCOME, WEBHOOK_QUEUE
from modules.harness.services.webhook_service import WebhookDeliverer
from modules.harness.workflows.webhook import WebhookWorkflows
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.adapters.pg_limits import PgTenantLimits
from modules.voice.adapters.pg_calls import PgCallLog
from modules.voice.contract import CallOutcomeRecorded
from modules.voice.domain.call_analysis import CallAnalysis
from modules.voice.domain.call_outcome import CallOutcome
from modules.voice.domain.calls import CallSummary, Turn
from tests.workflow_instances import fresh

SCHEMA = {"enabled": True, "name": "memnuniyet",
          "fields": [{"key": "puan", "type": "integer", "description": "Puan", "rule": {"min": 1, "max": 10}}]}
CALL = CallSummary("anket", 9.0, 1, (None, None), (None, None), (None, None), "silence", (),
                   transcript=(Turn("assistant", "Puanınız?", 100), Turn("user", "Dokuz", 900)),
                   outcome_schema=SCHEMA, assistant_version=3)
ANALYSIS = CallAnalysis("Özet", "positive", (), "", (), None, {"puan": (9, 1)})
OUTCOME = CallOutcome("memnuniyet", {"puan": 9}, {"puan": {"status": "ok"}}, {"puan": 1})


class _Published:
    def __init__(self, s, seen, fail=False):
        self._s, self._seen, self._fail = s, seen, fail

    async def publish(self, event):
        if self._fail:
            raise RuntimeError("yayın düştü")
        self._seen.append((event, self._s))


async def _record(log, tenant, actor):
    call_id = uuid.uuid4()
    await log.record(tenant, actor, CALL, call_id, "pending", "mühürlü")
    return call_id


async def _outcomes(sessions, tenant, call_id):
    async with tenant_session(sessions, tenant) as s:
        return (await s.execute(text("""
            SELECT assistant, assistant_version, schema_name, "values", statuses, turns FROM voice_call_outcomes
             WHERE tenant_id = :t AND call_id = :c"""), {"t": tenant, "c": call_id})).all()


async def _drop_calls(sessions, tenant, actor):
    async with tenant_session(sessions, tenant) as s:
        await s.execute(text("DELETE FROM voice_calls WHERE tenant_id = :t AND actor = :a"), {"t": tenant, "a": actor})


async def test_outcome_and_event_are_written_with_the_analysis_once(app_engine, tenants):
    acme = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    seen: list = []
    log = PgCallLog(sessions, events=lambda s: _Published(s, seen))
    try:
        call_id = await _record(log, acme, "gs-1")
        pending = await log.pending(acme, call_id)
        assert pending is not None and pending.outcome is not None and pending.call_at is not None
        assert [f.key for f in pending.outcome.fields] == ["puan"]                    # anlık görüntü kayıttan
        await log.save_analysis(acme, call_id, ANALYSIS, OUTCOME)
        rows = await _outcomes(sessions, acme, call_id)
        assert [tuple(r) for r in rows] == [("anket", 3, "memnuniyet", {"puan": 9}, {"puan": {"status": "ok"}},
                                             {"puan": 1})]
        assert [e for e, _ in seen] == [CallOutcomeRecorded(acme, call_id)]
        await log.save_analysis(acme, call_id, ANALYSIS, OUTCOME)                     # yeniden deneme: analiz kapalı
        assert len(await _outcomes(sessions, acme, call_id)) == 1 and len(seen) == 1
    finally:
        await _drop_calls(sessions, acme, "gs-1")


async def test_failed_publish_rolls_back_analysis_and_outcome(app_engine, tenants):
    """Tek transaction: olay yayınlanamazsa analiz de sonuç da yazılmaz (iş yeniden denenir)."""
    acme = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    log = PgCallLog(sessions, events=lambda s: _Published(s, [], fail=True))
    try:
        call_id = await _record(log, acme, "gs-2")
        with pytest.raises(RuntimeError):
            await log.save_analysis(acme, call_id, ANALYSIS, OUTCOME)
        assert await _outcomes(sessions, acme, call_id) == []
        assert await log.pending(acme, call_id) is not None                           # analiz hâlâ bekliyor
    finally:
        await _drop_calls(sessions, acme, "gs-2")


async def test_outcome_without_events_wiring_fails_loudly(app_engine, tenants):
    acme = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    log = PgCallLog(sessions)
    try:
        call_id = await _record(log, acme, "gs-3")
        with pytest.raises(RuntimeError):
            await log.save_analysis(acme, call_id, ANALYSIS, OUTCOME)
        await log.save_analysis(acme, call_id, ANALYSIS)                              # sonuçsuz analiz bağlamasız
        assert await _outcomes(sessions, acme, call_id) == []
    finally:
        await _drop_calls(sessions, acme, "gs-3")


async def test_outcomes_are_tenant_isolated_closed_to_ro_and_purged(app_engine, tenants, urls):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    log = PgCallLog(sessions, events=lambda s: _Published(s, []))
    ro = make_engine(urls["ro"])
    try:
        call_id = await _record(log, acme, "gs-4")
        await log.save_analysis(acme, call_id, ANALYSIS, OUTCOME)
        assert await _outcomes(sessions, globex, call_id) == []                       # başka kurum görmez
        with pytest.raises(DBAPIError):                                               # başka kurum adına yazılamaz
            async with tenant_session(sessions, globex) as s:
                await s.execute(text("""
                    INSERT INTO voice_call_outcomes (tenant_id, call_id, assistant, schema_name, "values", statuses,
                                                     turns)
                    VALUES (:t, :c, 'x', 'x', '{}', '{}', '{}')"""), {"t": acme, "c": call_id})
        with pytest.raises(DBAPIError):
            async with ro.connect() as conn:
                await conn.execute(text('SELECT "values" FROM voice_call_outcomes'))
        assert await log.purge_outcomes(acme, 30) == 0                                # yeni belge kalır
        async with tenant_session(sessions, acme) as s:
            await s.execute(text("UPDATE voice_call_outcomes SET created_at = now() - interval '31 days' "
                                 "WHERE tenant_id = :t AND call_id = :c"), {"t": acme, "c": call_id})
        assert await log.purge_outcomes(globex, 30) == 0
        assert await log.purge_outcomes(acme, 30) == 1
        assert await _outcomes(sessions, acme, call_id) == []
        async with tenant_session(sessions, acme) as s:                               # görüşme kaydı kalır
            assert (await s.execute(text("SELECT count(*) FROM voice_calls WHERE id = :c"),
                                    {"c": call_id})).scalar_one() == 1
    finally:
        await ro.dispose()
        await _drop_calls(sessions, acme, "gs-4")


async def test_rls_without_context_and_per_tenant(app_engine, tenants):
    """`test_rls`'in iki kuralı bu tablo için burada (en yeni tablo: eski göç turu testleri onu tohumuyla düşürür,
    paylaşılan `TENANT_TABLES` tohumuna yaslanılmaz): bağlamsız sıfır satır; kurum yalnızca kendi satırını görür."""
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    log = PgCallLog(sessions, events=lambda s: _Published(s, []))
    try:
        mine, theirs = await _record(log, acme, "gs-6"), await _record(log, globex, "gs-6")
        await log.save_analysis(acme, mine, ANALYSIS, OUTCOME)
        await log.save_analysis(globex, theirs, ANALYSIS, OUTCOME)
        async with app_engine.connect() as conn:
            assert (await conn.execute(text("SELECT count(*) FROM voice_call_outcomes"))).scalar() == 0
        async with tenant_session(sessions, acme) as s:
            rows = (await s.execute(text("SELECT tenant_id, call_id FROM voice_call_outcomes "
                                         "WHERE call_id IN (:a, :b)"), {"a": mine, "b": theirs})).all()
        assert [tuple(r) for r in rows] == [(acme, mine)]
    finally:
        await _drop_calls(sessions, acme, "gs-6")
        await _drop_calls(sessions, globex, "gs-6")


async def test_migration_0114_round_trip(migrated, owner_engine, tenants):
    """Geri alınır ve yeniden kurulur (RLS + FORCE yeniden kurulur). 0113'e iniş 0114'ten sonraki tabloları da düşürür;
    paylaşılan en yeni tablo tohumu (`_seed_late`) sonda geri konur (0115'in kurduğu varsayılan profil yerine tohumun
    profili, `test_guard_tables` gibi)."""
    from tests.fixtures.db import _alembic, _seed_late
    await owner_engine.dispose()
    try:
        _alembic(migrated, "downgrade", "0113")
        async with owner_engine.connect() as conn:
            assert (await conn.execute(text("SELECT to_regclass('voice_call_outcomes')"))).scalar() is None
            columns = (await conn.execute(text("""
                SELECT column_name FROM information_schema.columns
                 WHERE table_name = 'voice_calls' AND column_name IN ('outcome_schema', 'assistant_version')"""))).all()
        assert columns == []
        await owner_engine.dispose()
    finally:
        _alembic(migrated, "upgrade", "head")
        sessions = async_sessionmaker(owner_engine)
        for seeded in tenants.values():
            async with tenant_session(sessions, seeded["tenant"]) as s:
                await s.execute(text("DELETE FROM guard_profiles WHERE tenant_id = :t"), {"t": seeded["tenant"]})
            await _seed_late(sessions, seeded["tenant"])
    async with owner_engine.connect() as conn:
        forced = (await conn.execute(text("""
            SELECT relrowsecurity AND relforcerowsecurity FROM pg_class WHERE relname = 'voice_call_outcomes'"""))
        ).scalar_one()
    assert forced is True


# --- zincir: voice yayını → harness tüketicisi (gerçek DBOS) ---
class _Sender:
    async def post(self, url, body, headers):
        return True, None

    async def aclose(self):
        pass


@asynccontextmanager
async def _webhook_worker(engine, instance):
    await durable.launch(WEBHOOK_APP, engine, [Queue(WEBHOOK_QUEUE, worker_concurrency=2)], instances=[instance])
    try:
        yield
    finally:
        await durable.shutdown()


async def test_voice_outcome_event_reaches_the_webhook_consumer(app_engine, tenants, urls):
    """voice-worker'ın bağlaması (`CALL_EVENT_SUBSCRIPTIONS`, `WORKFLOW_CLASSES`) ile olay harness'ın
    `on_call_outcome` iş akışına gider; abone adrese içeriksiz teslim kaydı açılır."""
    acme = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    client = durable.make_client(urls["app"], instances=WORKFLOW_CLASSES)
    async with tenant_session(sessions, acme) as s:
        hook = (await s.execute(text("""
            INSERT INTO tenant_webhooks (tenant_id, url, events, secret)
            VALUES (:t, 'https://kurum.test/gs', ARRAY['voice.call.outcome_recorded'], 'whsec_x') RETURNING id"""),
            {"t": acme})).scalar_one()
    log = PgCallLog(sessions, events=lambda s: JobEvents(DbosJobs(s, client), CALL_EVENT_SUBSCRIPTIONS))
    deliverer = WebhookDeliverer(PgWebhooks(sessions, PgAuditLog), _Sender(),
                                 PgTenantLimits(sessions, load_defaults(get_settings().limits_file)))
    try:
        async with _webhook_worker(app_engine, fresh(WebhookWorkflows, deliverer, client)):
            call_id = await _record(log, acme, "gs-5")
            await log.save_analysis(acme, call_id, ANALYSIS, OUTCOME)
            event = CallOutcomeRecorded(acme, call_id)
            job_id = f"evt:{event.NAME}:{event.key}:{ON_CALL_OUTCOME}"
            assert await (await DBOS.retrieve_workflow_async(job_id)).get_result() == 1
        async with tenant_session(sessions, acme) as s:
            payload = (await s.execute(text("SELECT payload FROM webhook_deliveries WHERE tenant_id = :t "
                                            "AND webhook_id = :w"), {"t": acme, "w": hook})).scalar_one()
        assert payload["data"] == {"call_id": str(call_id)}
    finally:
        client.destroy()
        await _drop_calls(sessions, acme, "gs-5")
        async with tenant_session(sessions, acme) as s:
            await s.execute(text("DELETE FROM tenant_webhooks WHERE tenant_id = :t AND id = :w"), {"t": acme, "w": hook})
