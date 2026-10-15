"""Agent Protocol uyumu (AP adım 1): asistan uçları `langgraph_sdk`'ın kendi çağrılarıyla (`client.assistants.*`),
gerçek agent-service uygulamasına (ASGI). Veri studio sözleşmesinin sahtesinden; Postgres tarafı studio sözleşme
testinde (tests/contracts/studio/)."""
import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fastapi import Request
from langgraph_sdk.client import LangGraphClient

from apps.agent_service.api.auth import get_caller
from apps.agent_service.dependencies import get_assistant_store, get_tenant_limits
from apps.agent_service.domain.caller import CallerKey
from apps.agent_service.main import create_app
from modules.studio.contract import Definition
from tests.agent_service.fakes import FakeTenantLimits
from tests.contracts.studio.fakes import FakeAssistantCatalog

T, OTHER = uuid.uuid4(), uuid.uuid4()
DEF = Definition("strong", "Gizli talimat: asla gösterme", ())
T0 = datetime(2026, 10, 1, tzinfo=UTC)
CALLERS = {
    "sk-portal": CallerKey("sk-portal", T, "portal", purpose="portal-chat", user="u-1"),
    "sk-embed": CallerKey("sk-embed", T, "gomme", purpose="embed", embed_assistant="beta"),
    "sk-api": CallerKey("sk-api", T, "api"),
}


async def _caller(request: Request):
    return CALLERS[request.headers.get("authorization", "").removeprefix("Bearer ")]


@pytest.fixture
async def client():
    catalog = FakeAssistantCatalog()
    for i, (slug, name) in enumerate((("alfa", "Alfa İK"), ("beta", "Beta Satış"), ("gama", "Gama İK"))):
        catalog.add(T, slug, name, DEF, versions={1: (DEF, (), None), 2: (DEF, (), None)}, published=2,
                    description=f"{name} açıklaması", created_at=T0 + timedelta(days=i),
                    updated_at=T0 + timedelta(days=10 - i))
    catalog.add(T, "taslak", "Taslak İK", DEF)                                     # yayımlanmamış
    catalog.add(OTHER, "yabanci", "Yabancı İK", DEF, versions={1: (DEF, (), None)}, published=1)
    app = create_app()
    app.dependency_overrides[get_caller] = _caller
    app.dependency_overrides[get_assistant_store] = lambda: catalog
    app.dependency_overrides[get_tenant_limits] = lambda: FakeTenantLimits()
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://agent") as http:
        yield LangGraphClient(http)


def _as(key: str) -> dict:
    return {"headers": {"Authorization": f"Bearer {key}"}}


async def test_search_count_and_assistant_shape(client):
    found = await client.assistants.search(**_as("sk-portal"))
    assert [a["assistant_id"] for a in found] == ["assistant:alfa", "assistant:beta", "assistant:gama"]
    a = found[0]
    assert set(a) == {"assistant_id", "graph_id", "config", "context", "metadata", "version", "name",
                      "description", "created_at", "updated_at"}
    assert (a["graph_id"], a["version"], a["name"]) == ("assistant", 2, "Alfa İK")
    assert "Gizli talimat" not in str(found)                                       # tanım hiçbir alanda yok
    assert await client.assistants.count(**_as("sk-portal")) == 3
    assert await client.assistants.count(name="ik", **_as("sk-portal")) == 2


async def test_search_filters_sort_paging_and_select(client):
    s = client.assistants.search
    assert [a["name"] for a in await s(name="İK", **_as("sk-portal"))] == ["Alfa İK", "Gama İK"]
    assert [a["assistant_id"] for a in await s(sort_by="created_at", sort_order="desc", **_as("sk-portal"))] == [
        "assistant:gama", "assistant:beta", "assistant:alfa"]
    assert [a["assistant_id"] for a in await s(limit=1, offset=1, **_as("sk-portal"))] == ["assistant:beta"]
    assert await s(select=["assistant_id", "name"], limit=1, **_as("sk-portal")) == [
        {"assistant_id": "assistant:alfa", "name": "Alfa İK"}]
    assert await s(metadata={"ekip": "ik"}, **_as("sk-portal")) == []           # asistanlarda metadata yok
    assert await s(graph_id="pazaryeri", **_as("sk-portal")) == []
    page = await s(response_format="object", **_as("sk-portal"))
    assert len(page["assistants"]) == 3


async def test_get_and_schemas(client):
    got = await client.assistants.get("assistant:beta", **_as("sk-portal"))
    assert (got["assistant_id"], got["description"]) == ("assistant:beta", "Beta Satış açıklaması")
    schemas = await client.assistants.get_schemas("assistant:beta", **_as("sk-portal"))
    assert schemas["graph_id"] == "assistant" and schemas["input_schema"]["required"] == ["messages"]
    assert schemas["context_schema"]["type"] == "object" and schemas["context_schema"]["properties"] == {}
    for missing in ("assistant:taslak", "assistant:yabanci", "assistant:yok", "baska:beta"):
        with pytest.raises(httpx.HTTPStatusError) as e:
            await client.assistants.get(missing, **_as("sk-portal"))
        assert e.value.response.status_code == 404
        assert e.value.response.json()["error"]["code"] == "assistant_not_found"


async def test_embed_key_sees_only_its_assistant(client):
    assert [a["assistant_id"] for a in await client.assistants.search(**_as("sk-embed"))] == ["assistant:beta"]
    assert await client.assistants.count(**_as("sk-embed")) == 1
    assert await client.assistants.search(name="İK", **_as("sk-embed")) == []
    with pytest.raises(httpx.HTTPStatusError) as e:
        await client.assistants.get("assistant:alfa", **_as("sk-embed"))
    assert e.value.response.status_code == 404


@pytest.mark.parametrize("bad", [{"limit": 0}, {"limit": 101}, {"offset": -1}, {"sort_by": "graph_id"},
                                 {"sort_order": "rastgele"}, {"select": ["definition"]}])
async def test_invalid_search_is_422(client, bad):
    with pytest.raises(httpx.HTTPStatusError) as e:
        await client.assistants.search(**bad, **_as("sk-portal"))
    assert e.value.response.status_code == 422


async def test_api_key_not_yet_allowed(client):
    """Dışarı açma AP adım 4'te: o zamana kadar API anahtarı 404."""
    with pytest.raises(httpx.HTTPStatusError) as e:
        await client.assistants.search(**_as("sk-api"))
    assert e.value.response.status_code == 404
