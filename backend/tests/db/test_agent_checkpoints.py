"""Kesintili çalıştırma (göç 0035, ADR-044): kendi checkpointer'ımız gerçek Postgres'te — interrupt → devam,
listeleme, silme; RLS kurumları ayırır; hisar_ro okuyamaz."""
import json
import uuid

import pytest
from langchain_core.messages import HumanMessage
from langgraph.types import Command, interrupt
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker

from agent_service.adapters.checkpoint_db import PgCheckpointSaver
from agent_service.domain.caller import CallerKey
from agent_service.services.gateway_model import GatewayChatModel
from agent_service.services.harness import HisarMiddleware, build_agent, hisar_tool
from hisar_core.db import tenant_session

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
    mw = HisarMiddleware(allowed=["yaz"], max_turns=5, prepare=lambda m: m, run_tool=run_tool,
                         on_response=lambda m: None)
    return build_agent(model, [hisar_tool(SCHEMA)], "S", mw, checkpointer=saver)


async def test_interrupt_resume_list_delete_and_tenant_isolation(app_engine, tenants):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    saver, thread = PgCheckpointSaver(sessions, acme), str(uuid.uuid4())
    cfg = {"configurable": {"thread_id": thread}}
    ran: list = []
    gateway = Gateway()                               # model süreç dışında (LiteLLM); durum yalnızca veritabanında
    out = await _agent(saver, acme, ran, gateway).ainvoke({"messages": [HumanMessage("x")]}, config=cfg)
    assert out.get("__interrupt__") and ran == []                                   # araçta durdu, çalışmadı

    # Yeni süreç gibi: yeni ajan + yeni saver, durum yalnızca veritabanından
    done = await _agent(PgCheckpointSaver(sessions, acme), acme, ran, gateway).ainvoke(Command(resume="approve"), config=cfg)
    assert ran == ["approve"] and done["messages"][-1].content == "Bitti."           # kaldığı yerden sürdü

    assert len([c async for c in saver.alist(cfg)]) >= 2
    assert await PgCheckpointSaver(sessions, globex).aget_tuple(cfg) is None         # RLS: başka kurum görmez
    await saver.adelete_thread(thread)
    assert await saver.aget_tuple(cfg) is None


@pytest.mark.parametrize("table", ["agent_checkpoints", "agent_checkpoint_writes", "agent_checkpoint_blobs"])
async def test_checkpoints_are_closed_to_debug_role(ro_engine, table):
    async with ro_engine.connect() as conn:
        with pytest.raises(DBAPIError, match="permission denied"):
            await conn.execute(text(f"SELECT 1 FROM {table} LIMIT 1"))


async def test_sweeper_purges_stale_threads_only(app_engine, tenants):
    """Karar verilmemiş eski çalıştırma durumu süpürülür; yenisi kalır (ADR-044)."""
    from datetime import timedelta

    from agent_service.workflows.harness.retention import PgHarnessRetentionScope
    acme = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    old, fresh = str(uuid.uuid4()), str(uuid.uuid4())
    for thread in (old, fresh):
        await _agent(PgCheckpointSaver(sessions, acme), acme, [], Gateway()).ainvoke(
            {"messages": [HumanMessage("x")]}, config={"configurable": {"thread_id": thread}})
    async with tenant_session(sessions, acme) as s:
        await s.execute(text("UPDATE agent_checkpoints SET created_at = now() - interval '2 days' "
                             "WHERE tenant_id = :t AND thread_id = :th"), {"t": acme, "th": old})
    async with PgHarnessRetentionScope(sessions)(acme) as store:
        assert await store.purge_agent_checkpoints(timedelta(hours=24)) == 1
    saver = PgCheckpointSaver(sessions, acme)
    assert await saver.aget_tuple({"configurable": {"thread_id": old}}) is None
    assert await saver.aget_tuple({"configurable": {"thread_id": fresh}}) is not None
