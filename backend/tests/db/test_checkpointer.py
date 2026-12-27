"""Checkpointer (göç 0051, ADR-064): resmî `AsyncPostgresSaver`, kiracı ayrımı üstünde, gerçek Postgres'te —
interrupt → devam, listeleme, silme; RLS kurumları ayırır (okuma, yazma, kiracısız bağlantı); hisar_ro okuyamaz;
göç paketin şemasıyla aynı; süpürücü."""
import json
import uuid
from dataclasses import replace

import pytest
from langchain_core.messages import HumanMessage
from langgraph.types import Command, interrupt
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from modules.harness.adapters.tenant_checkpointers import TenantCheckpointers, conninfo
from modules.harness.domain.caller import CallerKey
from modules.harness.services.gateway_model import GatewayChatModel
from modules.harness.services.harness import HisarMiddleware, build_agent, hisar_tool

SCHEMA = {"type": "function", "function": {"name": "yaz", "description": "yaz",
                                           "parameters": {"type": "object", "properties": {"x": {"type": "string"}}}}}


class Gateway:
    def __init__(self):
        self.n = 0

    async def complete(self, caller, body):
        self.n += 1
        msg = ({"role": "assistant", "content": "", "tool_calls": [
            {"id": "c1", "type": "function", "function": {"name": "yaz", "arguments": json.dumps({"x": "1"})}}]}
               if self.n == 1 else {"role": "assistant", "content": "Bitti."})
        return {"choices": [{"message": msg}], "usage": {}}


def _agent(saver, tenant, ran, gateway):
    async def run_tool(name, args, call_id=None):
        decision = interrupt({"tool": name})
        ran.append(decision)
        return f"karar={decision}"
    model = GatewayChatModel(gateway=gateway, caller=CallerKey(key="k", tenant_id=tenant, alias=None),
                             model_name="x")
    mw = HisarMiddleware(allowed=["yaz"], max_turns=5, on_response=lambda m: None)
    return build_agent(model, [hisar_tool(SCHEMA, lambda args: run_tool("yaz", args))], "S", mw,
                       checkpointer=saver)


@pytest.fixture
async def savers(urls):
    pools = TenantCheckpointers(conninfo(urls["app"]))
    yield pools
    await pools.close()


async def test_interrupt_resume_list_delete_and_tenant_isolation(savers, tenants):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    saver, thread = await savers(acme), str(uuid.uuid4())
    cfg = {"configurable": {"thread_id": thread}}
    ran: list = []
    gateway = Gateway()                               # model süreç dışında (LiteLLM); durum yalnızca veritabanında
    out = await _agent(saver, acme, ran, gateway).ainvoke({"messages": [HumanMessage("x")]}, config=cfg)
    assert out.get("__interrupt__") and ran == []                                   # araçta durdu, çalışmadı

    # Yeni süreç gibi: yeni ajan + yeni saver, durum yalnızca veritabanından
    done = await _agent(await savers(acme), acme, ran, gateway).ainvoke(Command(resume="approve"), config=cfg)
    assert ran == ["approve"] and done["messages"][-1].content == "Bitti."           # kaldığı yerden sürdü

    assert len([c async for c in saver.alist(cfg)]) >= 2
    other = await savers(globex)
    assert await other.aget_tuple(cfg) is None                                    # RLS: başka kurum görmez
    assert [c async for c in other.alist(cfg)] == []
    await other.adelete_thread(thread)                                            # başkasınınkini silemez
    assert await saver.aget_tuple(cfg) is not None
    await saver.adelete_thread(thread)
    assert await saver.aget_tuple(cfg) is None


async def test_rows_carry_tenant_and_same_thread_id_stays_separate(savers, app_engine, tenants):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    thread = str(uuid.uuid4())
    cfg = {"configurable": {"thread_id": thread}}
    await _agent(await savers(acme), acme, [], Gateway()).ainvoke({"messages": [HumanMessage("x")]}, config=cfg)
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    async with tenant_session(sessions, acme) as s:                              # paket sütunu bilmez: varsayılan
        tenants_seen = (await s.execute(text("SELECT DISTINCT tenant_id FROM checkpoints WHERE thread_id = :th"),
                                        {"th": thread})).scalars().all()
    assert tenants_seen == [acme]
    # Aynı thread kimliğiyle başka kurum: kendi satırlarını açar (checkpoint kimliği farklı), ötekini görmez,
    # üzerine yazmaz; silme yalnızca kendi satırlarını siler
    before = (await (await savers(acme)).aget_tuple(cfg)).checkpoint["id"]
    await _agent(await savers(globex), globex, [], Gateway()).ainvoke({"messages": [HumanMessage("y")]}, config=cfg)
    assert (await (await savers(acme)).aget_tuple(cfg)).checkpoint["id"] == before
    theirs = await (await savers(globex)).aget_tuple(cfg)
    assert theirs is not None and theirs.checkpoint["id"] != before
    await (await savers(globex)).adelete_thread(thread)
    assert (await (await savers(acme)).aget_tuple(cfg)).checkpoint["id"] == before
    async with app_engine.connect() as conn:                                      # kiracı bağlamı yok: hiçbir satır
        assert (await conn.execute(text("SELECT count(*) FROM checkpoints"))).scalar_one() == 0


def test_migration_matches_package_schema():
    """Paket yükseltilip şeması değişirse kırılır: göç 0051 paketin MIGRATIONS listesiyle aynı kalmalı."""
    import importlib
    import re
    from pathlib import Path

    from langgraph.checkpoint.postgres.base import MIGRATIONS
    migration = importlib.import_module("migrations.versions.0051_langgraph_checkpointer")
    assert len(MIGRATIONS) - 1 == migration.PACKAGE_MIGRATION_VERSION
    source = re.sub(r"\s+", " ", Path(migration.__file__).read_text())
    for step in (MIGRATIONS[1], MIGRATIONS[2], MIGRATIONS[3]):
        columns = re.findall(r"^\s*(\w+ [A-Z]+[^,\n]*)", step.split("(", 1)[1], re.M)
        for col in columns:
            assert re.sub(r"\s+", " ", col.strip().rstrip(",")) in source, col
    assert "task_path TEXT NOT NULL DEFAULT ''" in source and "blob BYTEA," in source


@pytest.mark.parametrize("table", ["checkpoints", "checkpoint_writes", "checkpoint_blobs", "checkpoint_migrations"])
async def test_checkpoints_are_closed_to_debug_role(ro_engine, table):
    async with ro_engine.connect() as conn:
        with pytest.raises(DBAPIError, match="permission denied"):
            await conn.execute(text(f"SELECT 1 FROM {table} LIMIT 1"))


async def test_sweeper_collects_a_finished_run_left_behind(savers, app_engine, tenants):
    """Sonucu yazılıp durumu silinmeden düşen `/v1/runs` arka plan koşusu (CY): kalan thread süresi dolunca toplanır;
    aynı anda biten, kalıcı thread'deki koşununki kalır. Meta verisi gerçek koşudan."""
    from datetime import timedelta

    from modules.harness.workflows.retention import PgHarnessRetentionScope
    from tests.modules.harness.test_agent_runner import ScriptedModel, answer
    from tests.modules.harness.test_mcp_write import API, ask, runner
    acme = tenants["acme"]["tenant"]
    caller, saver = replace(API, tenant_id=acme), await savers(acme)
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    left, thread = uuid.uuid4(), str(uuid.uuid4())
    for run_id, extra in ((left, {}), (uuid.uuid4(), {"thread": thread})):
        out = await runner(ScriptedModel(answer("Bitti.")), saver=saver).handle(caller, ask(), run_id=run_id,
                                                                                durable=True, **extra)
        assert (out.release is None) is bool(extra)
        again = await runner(ScriptedModel(), saver=saver).handle(caller, ask(), run_id=run_id, durable=True,
                                                                  recovering=True, **extra)      # biten grafikten
        assert again.body["choices"] == out.body["choices"]
    async with PgHarnessRetentionScope(sessions)(acme) as store:
        assert await store.purge_agent_checkpoints(timedelta(hours=24)) == 0
    async with tenant_session(sessions, acme) as s:
        await s.execute(text("UPDATE checkpoints SET created_at = now() - interval '25 hours' "
                             "WHERE tenant_id = :t AND thread_id = ANY(:th)"), {"t": acme, "th": [str(left), thread]})
    async with PgHarnessRetentionScope(sessions)(acme) as store:
        assert await store.purge_agent_checkpoints(timedelta(hours=24)) == 1
    assert await saver.aget_tuple({"configurable": {"thread_id": str(left)}}) is None
    assert await saver.aget_tuple({"configurable": {"thread_id": thread}}) is not None


async def test_sweeper_purges_stale_threads_only(savers, app_engine, tenants):
    """Karar verilmemiş eski çalıştırma durumu süpürülür; yenisi ve Agent Protocol thread'ininki kalır (ADR-044;
    H20 adım 8a: thread'in durumu kalıcı, silme olayla)."""
    from datetime import timedelta

    from modules.harness.workflows.retention import PgHarnessRetentionScope
    acme = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    old, fresh, kept = str(uuid.uuid4()), str(uuid.uuid4()), str(uuid.uuid4())
    for thread in (old, fresh, kept):
        meta = {"hisar_thread": True} if thread == kept else {}
        await _agent(await savers(acme), acme, [], Gateway()).ainvoke(
            {"messages": [HumanMessage("x")]}, config={"configurable": {"thread_id": thread}, "metadata": meta})
    async with tenant_session(sessions, acme) as s:
        await s.execute(text("UPDATE checkpoints SET created_at = now() - interval '2 days' "
                             "WHERE tenant_id = :t AND thread_id = ANY(:th)"), {"t": acme, "th": [old, kept]})
    async with PgHarnessRetentionScope(sessions)(acme) as store:
        assert await store.purge_agent_checkpoints(timedelta(hours=24)) == 1
    saver = await savers(acme)
    assert await saver.aget_tuple({"configurable": {"thread_id": old}}) is None
    assert await saver.aget_tuple({"configurable": {"thread_id": fresh}}) is not None
    assert await saver.aget_tuple({"configurable": {"thread_id": kept}}) is not None
