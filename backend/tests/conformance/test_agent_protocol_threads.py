"""Agent Protocol uyumu (AP adım 2): thread uçları `langgraph_sdk`'ın kendi çağrılarıyla (`client.threads.*`),
gerçek agent-service uygulamasına (ASGI). Veri conversations sözleşmesinin sahtesinden; Postgres tarafı sözleşme
testinde (tests/contracts/conversations/)."""
import uuid

import httpx
import pytest
from fastapi import Request
from langgraph_sdk.client import LangGraphClient

from agent_service.api.auth import get_caller
from agent_service.dependencies import get_tenant_limits, get_threads
from agent_service.domain.caller import CallerKey
from agent_service.domain.run import key_ref
from agent_service.main import create_app
from hisar_core.limits import Limit
from modules.conversations.contract import ThreadMessage
from tests.agent_service.fakes import FakeTenantLimits
from tests.contracts.conversations.fakes import FakeThreads

T = uuid.uuid4()
CALLERS = {
    "sk-api": CallerKey("sk-api", T, "uygulama"),
    "sk-api-2": CallerKey("sk-api-2", T, "baska-uygulama"),
    "sk-portal": CallerKey("sk-portal", T, "portal", purpose="portal-chat", user="u-1"),
    "sk-embed": CallerKey("sk-embed", T, "gomme", purpose="embed", embed_assistant="beta"),
}


async def _caller(request: Request):
    return CALLERS[request.headers.get("authorization", "").removeprefix("Bearer ")]


@pytest.fixture
async def world():
    threads = FakeThreads()
    limits = FakeTenantLimits({T: {Limit.THREADS_PER_KEY: 3}})
    app = create_app()
    app.dependency_overrides[get_caller] = _caller
    app.dependency_overrides[get_threads] = lambda: threads
    app.dependency_overrides[get_tenant_limits] = lambda: limits
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://agent") as http:
        yield LangGraphClient(http), threads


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


async def test_state_and_history_from_messages(world):
    client, threads = world
    made = await client.threads.create(**_as("sk-api"))
    tid = uuid.UUID(made["thread_id"])
    threads.texts[tid] = [ThreadMessage(0, "user", "İzin kaç gün?"), ThreadMessage(1, "assistant", "14 gün."),
                          ThreadMessage(2, "user", "Ya mazeret?"), ThreadMessage(3, "assistant", "3 gün.")]
    state = await client.threads.get_state(made["thread_id"], **_as("sk-api"))
    assert [m["type"] for m in state["values"]["messages"]] == ["human", "ai", "human", "ai"]
    assert state["checkpoint"]["checkpoint_id"] == "4" and state["parent_checkpoint"]["checkpoint_id"] == "3"
    history = await client.threads.get_history(made["thread_id"], **_as("sk-api"))
    assert [h["checkpoint"]["checkpoint_id"] for h in history] == ["4", "2"]   # her asistan cevabından sonra
    assert len(history[1]["values"]["messages"]) == 2
    older = await client.threads.get_history(made["thread_id"], before={"configurable": {"checkpoint_id": "4"}},
                                             **_as("sk-api"))
    assert [h["checkpoint"]["checkpoint_id"] for h in older] == ["2"]
    assert key_ref("sk-api") == threads.threads[(T, tid)][0]                 # sahip anahtarın izi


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
