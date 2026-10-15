"""Agent Protocol uyumu (AP adım 2; H20 adım 8a): thread ve thread koşusu uçları `langgraph_sdk`'ın kendi
çağrılarıyla (`client.threads.*`, `client.runs.*`), gerçek agent-service uygulamasına (ASGI). Thread'ler conversations
sözleşmesinin sahtesinden, durum gerçek LangGraph checkpointer'ından (bellekte), koşular gerçek ajan döngüsüyle
(betikli model); Postgres tarafı sözleşme ve DB testlerinde."""
import uuid

import httpx
import pytest
from fastapi import Request
from langgraph_sdk.client import LangGraphClient

from apps.agent_service.api.auth import get_caller
from apps.agent_service.dependencies import get_tenant_limits, get_thread_run_service, get_thread_service, get_threads
from apps.agent_service.domain.caller import CallerKey
from apps.agent_service.domain.run import key_ref
from apps.agent_service.main import create_app
from hisar_core.limits import Limit
from tests.agent_service.fakes import FakeTenantLimits
from tests.agent_service.unit.test_agent_runner import ScriptedModel, answer, tool_call
from tests.agent_service.unit.test_mcp_write import ARGS
from tests.agent_service.unit.test_thread_runs import APPROVE_DEF, World

T = uuid.uuid4()
CALLERS = {
    "sk-api": CallerKey("sk-api", T, "uygulama", team_id="t"),
    "sk-api-2": CallerKey("sk-api-2", T, "baska-uygulama"),
    "sk-portal": CallerKey("sk-portal", T, "portal", purpose="portal-chat", user="u-1"),
    "sk-embed": CallerKey("sk-embed", T, "gomme", purpose="embed", embed_assistant="beta"),
}


async def _caller(request: Request):
    return CALLERS[request.headers.get("authorization", "").removeprefix("Bearer ")]


def _client(world: World):
    limits = FakeTenantLimits({T: {Limit.THREADS_PER_KEY: 3}})
    runs, threads = world.service()
    threads._limits = limits
    app = create_app()
    app.dependency_overrides[get_caller] = _caller
    app.dependency_overrides[get_threads] = lambda: world.threads
    app.dependency_overrides[get_tenant_limits] = lambda: limits
    app.dependency_overrides[get_thread_service] = lambda: threads
    app.dependency_overrides[get_thread_run_service] = lambda: runs
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://agent")


@pytest.fixture
async def world():
    w = World(ScriptedModel(answer("14 gün."), answer("3 gün.")))
    async with _client(w) as http:
        yield LangGraphClient(http), w.threads


def _as(key: str) -> dict:
    return {"headers": {"Authorization": f"Bearer {key}"}}


async def test_create_get_update_delete(world):
    client, _ = world
    made = await client.threads.create(metadata={"proje": "ik"}, graph_id="assistant", **_as("sk-api"))
    assert set(made) >= {"thread_id", "created_at", "updated_at", "metadata", "status", "values", "interrupts"}
    assert made["metadata"] == {"proje": "ik", "graph_id": "assistant"} and made["status"] == "idle"
    got = await client.threads.get(made["thread_id"], **_as("sk-api"))
    assert got["values"] == {"messages": []}
    updated = await client.threads.update(made["thread_id"], metadata={"durum": "acik"}, **_as("sk-api"))
    assert updated["metadata"] == {"proje": "ik", "graph_id": "assistant", "durum": "acik"}
    await client.threads.delete(made["thread_id"], **_as("sk-api"))
    with pytest.raises(httpx.HTTPStatusError) as e:
        await client.threads.get(made["thread_id"], **_as("sk-api"))
    assert e.value.response.status_code == 404


async def test_fixed_id_if_exists_and_owner_isolation(world):
    client, _ = world
    tid = str(uuid.uuid4())
    await client.threads.create(thread_id=tid, **_as("sk-api"))
    again = await client.threads.create(thread_id=tid, if_exists="do_nothing", **_as("sk-api"))
    assert again["thread_id"] == tid
    with pytest.raises(httpx.HTTPStatusError) as e:
        await client.threads.create(thread_id=tid, **_as("sk-api"))
    assert e.value.response.json()["error"]["code"] == "thread_exists"
    for call in (lambda: client.threads.get(tid, **_as("sk-api-2")),
                 lambda: client.threads.delete(tid, **_as("sk-api-2"))):
        with pytest.raises(httpx.HTTPStatusError) as e:
            await call()
        assert e.value.response.status_code == 404                           # başka anahtarın thread'i yok
    assert await client.threads.search(**_as("sk-api-2")) == []


async def test_search_count_and_limit(world):
    client, _ = world
    a = await client.threads.create(metadata={"tur": "ik"}, **_as("sk-api"))
    b = await client.threads.create(metadata={"tur": "satis"}, **_as("sk-api"))
    c = await client.threads.create(metadata={"tur": "ik"}, **_as("sk-api"))
    assert [t["thread_id"] for t in await client.threads.search(**_as("sk-api"))] == [
        c["thread_id"], b["thread_id"], a["thread_id"]]                      # varsayılan: son güncellenen önce
    assert [t["thread_id"] for t in await client.threads.search(metadata={"tur": "ik"}, sort_by="created_at",
                                                                sort_order="asc", **_as("sk-api"))] == [
        a["thread_id"], c["thread_id"]]
    assert [t["thread_id"] for t in await client.threads.search(ids=[b["thread_id"]], **_as("sk-api"))] == [
        b["thread_id"]]
    assert await client.threads.search(status="interrupted", **_as("sk-api")) == []
    assert await client.threads.search(select=["thread_id"], limit=1, **_as("sk-api")) == [
        {"thread_id": c["thread_id"]}]
    assert await client.threads.count(metadata={"tur": "ik"}, **_as("sk-api")) == 2
    with pytest.raises(httpx.HTTPStatusError) as e:                          # threads_per_key = 3
        await client.threads.create(**_as("sk-api"))
    assert (e.value.response.status_code, e.value.response.json()["error"]["code"]) == (429, "thread_limit_reached")


async def test_runs_state_and_history_from_checkpointer(world):
    client, threads = world
    made = await client.threads.create(**_as("sk-api"))
    tid = made["thread_id"]
    first = await client.runs.wait(tid, "assistant:jira-asistani", input={"messages": [
        {"role": "user", "content": "İzin kaç gün?"}]}, **_as("sk-api"))
    assert [m["type"] for m in first["messages"]] == ["human", "ai"]
    await client.runs.wait(tid, "assistant:jira-asistani", input={"messages": [
        {"role": "human", "content": "Ya mazeret?"}]}, **_as("sk-api"))
    state = await client.threads.get_state(tid, **_as("sk-api"))
    assert [m["content"] for m in state["values"]["messages"]] == ["İzin kaç gün?", "14 gün.", "Ya mazeret?",
                                                                   "3 gün."]
    assert state["checkpoint"]["checkpoint_id"] and state["parent_checkpoint"]["checkpoint_id"]
    history = await client.threads.get_history(tid, limit=50, **_as("sk-api"))
    assert history[0]["checkpoint"] == state["checkpoint"] and len(history) > 2
    older = await client.threads.get_history(tid, before=history[0]["checkpoint"], **_as("sk-api"))
    assert older[0]["checkpoint"] == history[0]["parent_checkpoint"]
    runs = await client.runs.list(tid, **_as("sk-api"))
    assert [r["status"] for r in runs] == ["success", "success"]
    got = await client.runs.get(tid, runs[0]["run_id"], **_as("sk-api"))
    assert got["thread_id"] == tid and got["assistant_id"] == "assistant:jira-asistani"
    assert (await client.runs.join(tid, runs[0]["run_id"], **_as("sk-api")))["messages"][-1]["content"] == "3 gün."
    parts = [p async for p in client.runs.join_stream(tid, runs[0]["run_id"], **_as("sk-api"))]   # yeniden bağlanma
    assert [p.event for p in parts] == ["metadata", "values", "end"]
    assert parts[0].data["run_id"] == runs[0]["run_id"] and parts[1].data["messages"][-1]["content"] == "3 gün."
    await client.runs.delete(tid, runs[1]["run_id"], **_as("sk-api"))
    assert len(await client.runs.list(tid, **_as("sk-api"))) == 1
    assert key_ref("sk-api") == threads.threads[(T, uuid.UUID(tid))][0]       # sahip anahtarın izi


async def test_interrupt_and_resume_with_command():
    w = World(ScriptedModel(tool_call("jira__createJiraIssue", ARGS), answer("SCRUM-12 açıldı.")), APPROVE_DEF)
    async with _client(w) as http:
        client = LangGraphClient(http)
        tid = (await client.threads.create(**_as("sk-api")))["thread_id"]
        stopped = await client.runs.wait(tid, "assistant:jira-asistani", input={"messages": [
            {"role": "user", "content": "SCRUM'a kayıt aç"}]}, **_as("sk-api"))
        assert stopped["__interrupt__"][0]["value"]["tool"] == "createJiraIssue"
        thread = await client.threads.get(tid, **_as("sk-api"))
        assert thread["status"] == "interrupted" and thread["interrupts"]
        parts = [p async for p in client.runs.stream(tid, "assistant:jira-asistani", command={"resume": "approve"},
                                                     **_as("sk-api"))]
        assert [p.event for p in parts][0] == "metadata" and parts[-1].event == "end"
        values = next(p.data for p in parts if p.event == "values")
        assert values["messages"][-1]["content"].strip() == "SCRUM-12 açıldı." and len(w.client.calls) == 1
        assert (await client.threads.get(tid, **_as("sk-api")))["status"] == "idle"


async def test_portal_and_embed_keys_have_no_threads(world):
    client, _ = world
    for key in ("sk-portal", "sk-embed"):
        with pytest.raises(httpx.HTTPStatusError) as e:
            await client.threads.create(**_as(key))
        assert e.value.response.status_code == 404


@pytest.mark.parametrize("call", ["copy", "update_state"])
async def test_unsupported_operations_are_rejected(world, call):
    client, _ = world
    made = await client.threads.create(**_as("sk-api"))
    with pytest.raises(httpx.HTTPStatusError) as e:
        if call == "copy":
            await client.threads.copy(made["thread_id"], **_as("sk-api"))
        else:
            await client.threads.update_state(made["thread_id"], {"messages": []}, **_as("sk-api"))
    assert e.value.response.status_code in (404, 405)
