"""HTTP sözleşmesi: bağlantı açma saga'sı (DZ3 A3, ANAYASA §5 Saga + Idempotency).

Satır önce yazılır, LiteLLM sunucusu açılış işinde bağlantı kimliğiyle kurulur; istek sonucu bir süre bekler, sürerse
202 + `provision_status=provisioning`. `Idempotency-Key` aynı istekle ikinci bağlantı açmaz.
"""
from uuid import UUID

import pytest

from modules.connections.contract import PROVISION_WORKFLOW
from modules.connections.domain.mcp import user_server_id
from tests.contracts.connections.fakes import run_provision

from .conftest import CSRF, SECRET_BOX
from .test_assistants_api import _setup
from .test_mcp_api import CUSTOM
from .test_mcp_oauth_api import USER_MODE, oauth  # noqa: F401 — fikstür


def _key(value: str) -> dict:
    return {**CSRF, "Idempotency-Key": value}


async def test_server_id_is_the_connection_id_and_secret_leaves_the_row(client, idp, world, mcp_gw):
    await _setup(client, idp, world)
    r = await client.post("/mcp/connections", json=CUSTOM, headers=CSRF)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["provision_status"] == "ready" and body["status"] == "pending"
    assert set(mcp_gw.servers) == {body["id"]}                       # deterministik: yeniden deneme aynı kimlik
    assert world.mcp_provision[UUID(body["id"])] == ("bearer", None)  # açılış bitti: şifreli sır satırda kalmaz
    connection = world.mcp[UUID(body["id"])][1]
    assert connection.server_id == body["id"] and connection.provision_status == "ready"
    assert all(j.workflow != PROVISION_WORKFLOW for j in world.jobs)


async def test_secret_is_sealed_in_the_row_while_provisioning(client, idp, world, mcp_gw, job_results):
    """Süre dolarsa 202; iş akışı girdisi yalnızca kimlik, sır satırda şifreli (bağlam bağlantı kimliği)."""
    t = await _setup(client, idp, world)
    job_results.pending = True
    r = await client.post("/mcp/connections", json=CUSTOM, headers=CSRF)
    assert r.status_code == 202, r.text
    body = r.json()
    connection_id = UUID(body["id"])
    assert body["provision_status"] == "provisioning" and mcp_gw.servers == {}
    (job,) = [j for j in world.jobs if j.workflow == PROVISION_WORKFLOW]
    assert job.args == (str(t.id), body["id"]) and job.job_id == f"provision:{body['id']}"
    auth, sealed = world.mcp_provision[connection_id]
    assert auth == "bearer" and "gizli" not in sealed
    assert await SECRET_BOX.open(sealed, f"mcp:{connection_id}") == "gizli-belirtec"
    listed = (await client.get("/mcp/connections")).json()
    assert [c["provision_status"] for c in listed] == ["provisioning"]       # ön yüz listeyi yoklar

    # İş akışı sonra biter (kurtarmada aynı adımlar yeniden koşabilir: ikinci koşu bir şey değiştirmez)
    svc = job_results._provisioning()
    assert await run_provision(svc, t.id, connection_id) == "ready"
    assert await run_provision(svc, t.id, connection_id) == "ready"
    assert set(mcp_gw.servers) == {body["id"]} and mcp_gw.servers[body["id"]]["secret"] == "gizli-belirtec"
    assert (await client.get("/mcp/connections")).json()[0]["provision_status"] == "ready"


async def test_gateway_failure_compensates_and_the_name_can_be_retried(client, idp, world, mcp_gw):
    t = await _setup(client, idp, world)
    mcp_gw.down = True
    r = await client.post("/mcp/connections", json=CUSTOM, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (502, "gateway_unavailable")
    assert world.mcp == {} and mcp_gw.servers == {}
    failed = [d for tid, a, _, d in world.audit if tid == t.id and a == "mcp.provision_failed"]
    assert failed == [{"error_code": "gateway_unavailable"}]
    mcp_gw.down = False
    assert (await client.post("/mcp/connections", json=CUSTOM, headers=CSRF)).status_code == 201


async def test_rejected_credentials_delete_the_created_server(client, idp, world, mcp_gw):
    await _setup(client, idp, world)
    mcp_gw.auth_failed = True
    r = await client.post("/mcp/connections", json=CUSTOM, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (502, "mcp_auth_failed")
    assert world.mcp == {} and mcp_gw.servers == {}                  # telafi: LiteLLM'de artık kalmadı


async def test_idempotency_key_returns_the_first_connection(client, idp, world, mcp_gw):
    await _setup(client, idp, world)
    first = await client.post("/mcp/connections", json=CUSTOM, headers=_key("baglanti-0001"))
    again = await client.post("/mcp/connections", json=CUSTOM, headers=_key("baglanti-0001"))
    assert first.status_code == again.status_code == 201
    assert again.json()["id"] == first.json()["id"] and len(world.mcp) == 1 and len(mcp_gw.servers) == 1
    other = await client.post("/mcp/connections", json={**CUSTOM, "name": "Başka Sistem"},
                              headers=_key("baglanti-0001"))
    assert (other.status_code, other.json()["error"]["code"]) == (422, "idempotency_key_reused")


async def test_failed_request_releases_its_idempotency_key(client, idp, world, mcp_gw):
    await _setup(client, idp, world)
    mcp_gw.down = True
    assert (await client.post("/mcp/connections", json=CUSTOM, headers=_key("baglanti-0002"))).status_code == 502
    mcp_gw.down = False
    r = await client.post("/mcp/connections", json=CUSTOM, headers=_key("baglanti-0002"))
    assert r.status_code == 201 and len(world.mcp) == 1


async def test_validation_error_releases_the_key(client, idp, world):
    await _setup(client, idp, world)
    world.mcp_connections_per_tenant = 0
    r = await client.post("/mcp/connections", json=CUSTOM, headers=_key("baglanti-0003"))
    assert r.json()["error"]["code"] == "mcp_connection_limit_reached"
    world.mcp_connections_per_tenant = 10
    assert (await client.post("/mcp/connections", json=CUSTOM, headers=_key("baglanti-0003"))).status_code == 201


async def test_api_connection_uses_the_same_saga(client, idp, world, mcp_gw, api_bridge, job_results):
    from .test_api_connections_api import BASE, SPEC
    await _setup(client, idp, world)
    body = {**BASE, "source": {"kind": "openapi", "spec_text": SPEC}, "selected": ["izinBakiyesi"]}
    job_results.pending = True
    r = await client.post("/mcp/api/connections", json=body, headers=_key("api-baglanti-1"))
    assert r.status_code == 202 and r.json()["kind"] == "api" and mcp_gw.servers == {}
    replay = await client.post("/mcp/api/connections", json=body, headers=_key("api-baglanti-1"))
    assert replay.status_code == 202 and replay.json()["id"] == r.json()["id"]
    assert len([j for j in world.jobs if j.workflow == PROVISION_WORKFLOW]) == 1


@pytest.mark.usefixtures("oauth")
async def test_mixed_mode_second_server_has_a_derived_id(client, idp, world, mcp_gw):
    """Karma kipte kullanıcı kimlikli ikinci sunucunun kimliği bağlantı kimliğinden UUIDv5 (yeniden denemede aynı)."""
    await _setup(client, idp, world)
    r = await client.post("/mcp/connections", json={**USER_MODE, "identity_mode": "mixed", "auth": "bearer",
                                                   "secret": "kurum"}, headers=CSRF)
    assert r.status_code == 201, r.text
    connection_id = UUID(r.json()["id"])
    assert set(mcp_gw.servers) == {str(connection_id), user_server_id(connection_id)}
    assert world.mcp[connection_id][1].user_server_id == user_server_id(connection_id)

