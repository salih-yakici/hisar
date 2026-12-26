"""ADR-048 gerçek SQL: araç kataloğu (portal yazar, ingest gömer, ajan okur ve sıralar), webhook teslim kaydı,
arka plan koşusunun kuyruğa girmesi ve alınması (DBOS, H20 adım 7b); kiracı ayrımı."""
import asyncio
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from apps.portal_api.wiring.jobs import WORKFLOW_CLASSES
from hisar_core.db import tenant_session
from hisar_core.durable import make_client
from hisar_core.errors import AppError
from modules.connections.adapters.pg_mcp import PgMcpRepository
from modules.connections.adapters.pg_tool_catalog import PgToolCatalog
from modules.connections.contract import McpTool
from modules.connections.workflows.tool_catalog import PgToolCatalogScope
from modules.harness.adapters.pg_runs import PgRunStore
from modules.harness.adapters.pg_webhooks import PgWebhooks
from modules.harness.domain.run import Reservation
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.adapters.pg_idempotency import PgIdempotency


def _vec(i: int) -> list[float]:
    v = [0.0] * 1024
    v[i] = 1.0
    return v


async def _connection(sessions, tenant) -> uuid.UUID:
    async with tenant_session(sessions, tenant) as s:
        cid = (await s.execute(text("SELECT id FROM mcp_connections WHERE tenant_id = :t AND slug = 'ik-sistemi'"),
                               {"t": tenant})).scalar_one()
        await s.execute(text("""UPDATE mcp_connections SET status = 'approved',
                                enabled_tools = ARRAY['izin_bakiyesi', 'arac_1', 'arac_2'],
                                write_tools = ARRAY['izin_talebi'] WHERE tenant_id = :t AND id = :c"""),
                        {"t": tenant, "c": cid})
    return cid


async def test_catalog_write_embed_read_rank_and_isolation(app_sessions, tenants):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    cid = await _connection(app_sessions, acme)
    tools = [McpTool("izin_bakiyesi", None, "Kalan izin", True, input_schema={"type": "object"}),
             McpTool("arac_1", None, "Birinci", True, input_schema={"type": "object"}),
             McpTool("arac_2", None, "İkinci", True, input_schema={"type": "object"}),
             McpTool("izin_talebi", None, "Talep", False, input_schema={"type": "object"}),
             McpTool("kapali", None, "Açılmamış", True, input_schema={"type": "object"})]
    async with tenant_session(app_sessions, acme) as s:
        await PgMcpRepository(s, acme).save_catalog(cid, tools)
    # ingest-worker: gömmesi olmayanları bulur ve yazar
    async with PgToolCatalogScope(app_sessions)(acme) as jobs:
        pending = await jobs.unembedded_tools(100)
        assert {n for _, n, _ in pending} == {t.name for t in tools}
        assert any("İK sistemi" in txt for _, _, txt in pending)
        await jobs.set_tool_embeddings([(c, n, _vec(i)) for i, (c, n, _) in enumerate(sorted(pending))])
    directory = PgToolCatalog(app_sessions, PgAuditLog)
    opened = await directory.tools(acme, ("ik-sistemi",))
    assert {t.name for t in opened} == {"izin_bakiyesi", "arac_1", "arac_2", "izin_talebi"}    # kapalı yok
    assert all(t.embedded for t in opened)
    order = sorted(n for _, n, _ in pending)
    target = order.index("arac_2")
    ranked = await directory.rank(acme, ("ik-sistemi",), _vec(target), 2)
    assert ranked[0][:2] == ("ik-sistemi", "arac_2") and ranked[0][2] > 0.99
    # Açıklama değişince gömme düşer (yeniden gömülür); listeden çıkan araç silinir
    async with tenant_session(app_sessions, acme) as s:
        await PgMcpRepository(s, acme).save_catalog(cid, [*tools[:2], McpTool("arac_2", None, "Değişti", True,
                                                                               input_schema={"type": "object"})])
    async with PgToolCatalogScope(app_sessions)(acme) as jobs:
        assert [n for _, n, _ in await jobs.unembedded_tools(100)] == ["arac_2"]
    assert {t.name for t in await directory.tools(acme, ("ik-sistemi",))} == {"izin_bakiyesi", "arac_1", "arac_2"}
    assert await directory.tools(globex, ("ik-sistemi",)) == []          # globex'in bağlantısı onaylı değil


async def test_webhook_record_suspends_after_failures(app_sessions, owner_engine, urls, tenants):
    acme = tenants["acme"]["tenant"]
    client = make_client(urls["app"], instances=WORKFLOW_CLASSES)
    hooks = PgWebhooks(app_sessions, PgAuditLog, client)
    async with tenant_session(app_sessions, acme) as s:
        await s.execute(text("UPDATE tenant_webhooks SET status = 'active', failures = 0 WHERE tenant_id = :t"),
                        {"t": acme})
    (webhook_id,) = await hooks.subscribers(acme, "run.completed")
    assert await hooks.active_by_url(acme, "https://x.test/h") == webhook_id            # koşu başına webhook (8d)
    assert await hooks.active_by_url(acme, "https://baska.test/h") is None
    assert await hooks.subscribers(acme, "run.failed") == []
    suspended = False
    for _ in range(3):
        did = await hooks.add_delivery(acme, webhook_id, "run.completed", {"id": "evt"})
        d = await hooks.delivery(acme, did)
        assert d["url"] == "https://x.test/h" and d["secret"] == "whsec_x"
        suspended = await hooks.record(acme, did, ok=False, attempts=6, error="HTTP 500", final=True, suspend_after=3)
    client.destroy()
    assert suspended and await hooks.subscribers(acme, "run.completed") == []
    async with owner_engine.connect() as conn:          # teslim işi kayıtla aynı transaction'da kuyrukta (H17)
        queued = (await conn.execute(text("SELECT queue_name FROM dbos.workflow_status WHERE workflow_uuid = :id"),
                                     {"id": f"wh:{did}"})).scalar_one()
    assert queued == "harness.webhook"
    async with tenant_session(app_sessions, acme) as s:
        audit = (await s.execute(text("SELECT count(*) FROM audit_log WHERE tenant_id = :t "
                                      "AND action = 'webhook.suspended'"), {"t": acme})).scalar_one()
    assert audit >= 1


async def test_background_run_is_queued_with_row_and_cleared_when_done(app_sessions, owner_engine, ro_engine, urls,
                                                                      tenants):
    """Koşu satırı ve DBOS işi aynı transaction'da (yalnızca kimlikler); işçi tek alır, kurtarmada yeniden alır;
    koşu bitince şifreli anahtar, dosyalar ve karar silinir; onaylı devam yalnızca beklenen işlemle kuyruğa girer."""
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    client = make_client(urls["app"], instances=WORKFLOW_CLASSES)
    store = PgRunStore(app_sessions, client)
    rid, aid = uuid.uuid4(), uuid.uuid4()
    run = await store.enqueue(acme, rid, "d" * 24, None, "assistant:x", {"messages": []}, "v1.gizli", {"a": "MQ=="},
                              limit=1000)
    assert run.status == "queued" and run.durable
    assert await store.claim(globex, rid) is None                                          # kiracı ayrımı
    assert (await store.find(acme, rid)).id == rid and await store.find(globex, rid) is None
    first, again = await store.claim(acme, rid), await store.claim(acme, rid)
    assert first.run.status == "running" and not first.recovered and first.files == {"a": "MQ=="}
    assert again.recovered and again.key_sealed == "v1.gizli"                             # düşen işin kurtarılması
    await store.update(acme, rid, "requires_action", {"text": "onay"}, {"action": {"id": str(aid)}})
    assert await store.claim(acme, rid) is None                                            # beklerken alınmaz
    assert await store.requeue(acme, rid, uuid.uuid4(), "e" * 24, "v1.yeni", {"action": {}}) is None   # başka işlem
    queued = await store.requeue(acme, rid, aid, "e" * 24, "v1.yeni",
                                 {"action": {"id": str(aid), "decision": "approve"}})
    assert queued.status == "queued" and queued.key_ref == "e" * 24 and (await store.claim(acme, rid)).command["action"]["decision"] == "approve"
    await store.update(acme, rid, "completed", {"text": "tamam"})
    client.destroy()
    async with owner_engine.connect() as conn:
        jobs = (await conn.execute(text("""
            SELECT w.workflow_uuid, w.queue_name, w.queue_partition_key, coalesce(w.inputs, i.inputs) AS inputs
              FROM dbos.workflow_status w LEFT JOIN dbos.workflow_input i USING (workflow_uuid)
             WHERE w.workflow_uuid LIKE :p ORDER BY w.created_at"""), {"p": f"run:{rid}:%"})).all()
    assert [(j.workflow_uuid, j.queue_name, j.queue_partition_key) for j in jobs] == [
        (f"run:{rid}:start", "harness.runs", str(rid)), (f"run:{rid}:{aid}", "harness.runs", str(rid))]
    assert all(j.inputs and str(rid) in j.inputs and "gizli" not in j.inputs and "yeni" not in j.inputs
               for j in jobs)                                                              # DBOS'ta yalnızca kimlik
    async with tenant_session(app_sessions, acme) as s:                                    # RLS: kiracı bağlamı
        left = (await s.execute(text("SELECT key_sealed, input_files, command FROM runs WHERE tenant_id = :t "
                                     "AND id = :id"), {"t": acme, "id": rid})).one()
    assert tuple(left) == (None, None, None)
    async with ro_engine.connect() as conn:                                                # hisar_ro göremez
        with pytest.raises(DBAPIError):
            await conn.execute(text("SELECT key_sealed FROM runs LIMIT 1"))


async def test_key_run_and_job_are_written_together_or_not_at_all(app_sessions, owner_engine, urls, tenants):
    """CY2 K1: `Idempotency-Key`, koşu satırı ve iş tek işlemde. Tekrar (sınır dolu olsa da) ve yarışan istek ilk koşuyu
    döner; sınıra takılan ya da ortada düşen istek anahtarı da bırakmaz; başka kurumun aynı anahtarı ayrıdır."""
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    client, broken = make_client(urls["app"], instances=WORKFLOW_CLASSES), make_client(urls["app"], instances={})
    scope = f"runs.create:task:{uuid.uuid4()}"

    async def enqueue(key, *, tenant=acme, limit=1000, body="h1", jobs=client):
        rid = uuid.uuid4()
        run = await PgRunStore(app_sessions, jobs, PgIdempotency).enqueue(
            tenant, rid, "d" * 24, None, "assistant:x", {"messages": []}, "v1.k", {}, limit=limit,
            reservation=Reservation(scope, key, body))
        return run and (run.id, run.id == rid)

    async def left(key):
        async with tenant_session(app_sessions, acme) as s:
            return (await s.execute(text("SELECT count(*) FROM idempotency_keys WHERE tenant_id = :t AND scope = :s "
                                         "AND key = :k"), {"t": acme, "s": scope, "k": key})).scalar_one()

    first, opened = await enqueue("tetik-01")
    assert opened and await enqueue("tetik-01", limit=0) == (first, False)
    with pytest.raises(AppError, match="idempotency_key_reused"):
        await enqueue("tetik-01", body="h2")
    assert (await enqueue("tetik-01", tenant=globex))[1]
    assert await enqueue("tetik-02", limit=0) is None and await left("tetik-02") == 0
    with pytest.raises(LookupError):                                       # iş kuyruğa giremedi: işlemin ortası
        await enqueue("tetik-02", jobs=broken)
    assert await left("tetik-02") == 0 and (await enqueue("tetik-02"))[1]
    racing = await asyncio.gather(*(enqueue("tetik-03") for _ in range(4)))
    assert len({rid for rid, _ in racing}) == 1 and sum(new for _, new in racing) == 1
    client.destroy()
    broken.destroy()
    async with tenant_session(app_sessions, acme) as s:
        stored = (await s.execute(text("SELECT response ->> 'run_id' FROM idempotency_keys WHERE tenant_id = :t "
                                       "AND scope = :s"), {"t": acme, "s": scope})).scalars().all()
    async with owner_engine.connect() as conn:
        jobs = (await conn.execute(text("SELECT count(*) FROM dbos.workflow_status WHERE workflow_uuid = ANY(:ids)"),
                                   {"ids": [f"run:{r}:start" for r in stored]})).scalar_one()
    assert len(stored) == jobs == 3


async def test_thread_runs_one_running_per_thread_limit_activity_and_delete(app_sessions, urls, tenants):
    """H20 adım 8a, gerçek SQL: thread'de tek süren koşu (istek süreci ile işçi yarışı DB'de durur), bayat istek
    koşusu thread'i kilitlemez, kiracı başına arka plan sınırı, thread durumu ve bitmiş koşunun silinmesi."""
    acme = tenants["acme"]["tenant"]
    client = make_client(urls["app"], instances=WORKFLOW_CLASSES)
    store, thread, key = PgRunStore(app_sessions, client), uuid.uuid4(), "f" * 24
    here = await store.start_thread_run(acme, uuid.uuid4(), thread, key, None, "assistant:x", {"messages": []})
    assert here.status == "running" and here.thread_id == thread and not here.durable
    assert await store.start_thread_run(acme, uuid.uuid4(), thread, key, None, "assistant:x", {}) is None
    queued = await store.enqueue(acme, uuid.uuid4(), key, None, "assistant:x", {}, "v1.k", {}, limit=1000,
                                 thread_id=thread)
    assert await store.claim(acme, queued.id) == "busy"                                  # runs_thread_running
    assert await store.thread_activity(acme, [thread]) == {thread: "busy"}
    assert await store.start_thread_run(acme, uuid.uuid4(), thread, key, None, "assistant:x", {}) is None  # kuyruk var
    other, stale = uuid.uuid4(), uuid.uuid4()
    async with tenant_session(app_sessions, acme) as s:            # istek sürecinde yarım kalmış koşu (süreç düştü)
        await s.execute(text("""INSERT INTO runs (tenant_id, id, thread_id, key_ref, model, status, channel,
                                                  created_at, updated_at)
                                VALUES (:t, :id, :th, :k, 'assistant:x', 'running', 'api', now() - interval '2 hours',
                                        now() - interval '2 hours')"""), {"t": acme, "id": stale, "th": other, "k": key})
    again = await store.start_thread_run(acme, uuid.uuid4(), other, key, None, "assistant:x", {})
    assert again is not None and (await store.get(acme, stale, key)).error_code == "interrupted"
    await store.update(acme, again.id, "requires_action", {"text": "onay"}, {"action": {"id": "a"}})
    assert (await store.thread_activity(acme, [other]))[other] == "interrupted"
    assert await store.delete_run(acme, here.id, "e" * 24) is None                       # başka anahtar
    assert await store.delete_run(acme, here.id, key) is False                           # sürüyor
    await store.update(acme, here.id, "completed", {"text": "x"})
    assert await store.delete_run(acme, here.id, key) is True and await store.get(acme, here.id, key) is None
    assert [r.id for r in await store.thread_runs(acme, thread, key, 10, 0)] == [queued.id]
    assert await store.enqueue(acme, uuid.uuid4(), key, None, "assistant:x", {}, "v1.k", {}, limit=1) is None
    client.destroy()
