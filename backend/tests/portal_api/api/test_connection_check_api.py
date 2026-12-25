"""ARC HTTP sözleşmesi: `POST /mcp/connections/{id}/check` ve bağlantı listesinde sağlık / uç sayısı."""
import pytest

from apps.portal_api.wiring.connections import get_check_bridge
from hisar_core.identity import Role
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_api_operations_api import READ, WRITE, _api, _error
from .test_assistants_api import _setup
from .test_mcp_api import _approve, _connect


@pytest.fixture(autouse=True)
def bridge(client, api_bridge):
    client._transport.app.dependency_overrides[get_check_bridge] = lambda: api_bridge
    return api_bridge


async def test_mcp_check_and_list(client, idp, world, mcp_gw, resolver, bridge):
    t = await _setup(client, idp, world)
    c = await _connect(client)
    url = f"/mcp/connections/{c['id']}/check"
    assert _error(await client.post(url, headers=CSRF)) == (409, "mcp_not_approved")
    await _approve(client, world, mcp_gw, resolver, t, c["id"])
    r = await client.post(url, headers=CSRF)
    assert r.status_code == 200, r.text
    body = r.json()
    assert (body["operations"], body["skipped"], body["unfinished"], body["measured"]) == ([], [], 0, True)
    health = body["connection"]["health"]
    assert (health["status"], health["reason"], health["latency_ms"], health["source"]) == ("ok", None, 40, None)
    listed = (await client.get("/mcp/connections")).json()[0]
    assert (listed["health"]["status"], listed["operation_count"]) == ("ok", None)
    assert _error(await client.post(url, headers=CSRF)) == (429, "rate_limited")
    assert bridge.checks == [] and len(mcp_gw.probes) == 1


async def test_rest_check_needs_permission(client, idp, world, mcp_gw, resolver, bridge):
    t = await _setup(client, idp, world)
    c = await _api(client, [READ, WRITE])
    await _approve(client, world, mcp_gw, resolver, t, c["id"])
    url = f"/mcp/connections/{c['id']}/check"
    r = await client.post(url, headers=CSRF)
    assert r.status_code == 200 and "GIZLI" not in r.text, r.text
    assert [(o["name"], o["health"]["status"]) for o in r.json()["operations"]] == [("izin", "unknown"),
                                                                                    ("talep_ac", "unknown")]
    assert r.json()["connection"]["operation_count"] == 2
    # Uçları okumayan yanıt türetilmiş durum uydurmaz
    r = await client.patch(f"/mcp/connections/{c['id']}", json={"context": "x"}, headers=CSRF)
    assert (r.json()["health"], r.json()["operation_count"]) == (None, None)
    world.add_user(t, "kc-uye", Role.MEMBER)
    await sign_in(client, idp, claims("kc-uye", "acme"))
    assert _error(await client.post(url, headers=CSRF)) == (403, "forbidden")
    assert len(bridge.checks) == 1
