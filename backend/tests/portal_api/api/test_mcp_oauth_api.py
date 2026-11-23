"""HTTP sözleşmesi: kullanıcı başına OAuth (ADR-072, KK2) — kimlik kipiyle bağlanma (keşif + DCR ya da elle
istemci), başlat / geri dönüş (PKCE, `state` kullanıcıya bağlı ve tek kullanımlık), belirteç kullanıcının kimliğiyle
geçide, katalog bağlayan yöneticinin hesabıyla, karma kipte izin ayrımı, kullanıcı çıkınca belirteç silme."""
from urllib.parse import parse_qs, urlsplit
from uuid import UUID

import pytest

from apps.portal_api import dependencies as deps
from hisar_core.crypto import LocalCrypto
from hisar_core.identity import Role
from hisar_core.secretbox import SecretBox
from modules.connections.domain.oauth import AuthServer, Tokens
from modules.connections.services.mcp_service import McpService
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_assistants_api import _setup
from .test_mcp_api import _run_team_sync

USER_MODE = {"name": "Jira Bulut", "url": "https://mcp.example.com/v1/mcp", "auth": "none",
             "identity_mode": "user"}


class FakeOAuthServer:
    def __init__(self) -> None:
        self.registered: list[tuple] = []
        self.exchanged: list[tuple] = []
        self.dcr = True

    async def discover(self, mcp_url):
        return AuthServer("https://mcp.example.com", "https://mcp.example.com/v1/authorize",
                          "https://mcp.example.com/v1/token",
                          "https://mcp.example.com/v1/register" if self.dcr else None, ("read",))

    async def register(self, server, redirect_uri, client_name, scopes):
        if not server.registration_endpoint:            # gerçek adaptör gibi
            from hisar_core.errors import AppError
            raise AppError("mcp_oauth_registration_failed", 422, "x")
        self.registered.append((redirect_uri, client_name, scopes))
        return "dcr-client", "dcr-secret"

    async def exchange(self, client, secret, code, verifier, redirect_uri, resource):
        self.exchanged.append((client.client_id, secret, code, verifier, redirect_uri, resource))
        return Tokens(f"at-{code}", "rt", 3600)


class FakeFlows:
    def __init__(self) -> None:
        self.items: dict = {}

    async def put(self, state, flow, ttl_s):
        self.items[state] = flow

    async def pop(self, state):
        return self.items.pop(state, None)


@pytest.fixture
def oauth(client):
    server, flows = FakeOAuthServer(), FakeFlows()
    client._transport.app.dependency_overrides.update({  # type: ignore[attr-defined]
        deps.get_mcp_oauth_server: lambda: server, deps.get_mcp_oauth_flows: lambda: flows,
        deps.get_oauth_secret_box: lambda: LocalCrypto(SecretBox("t" * 40))})          # ortamdan bağımsız (CI'da anahtar yok)
    return server, flows


async def _connect(client, body):
    r = await client.post("/mcp/connections", json=body, headers=CSRF)
    assert r.status_code == 201, r.text
    return r.json()


async def _link(client, connection_id, code="kod-1", return_to="/mcp"):
    r = await client.post("/mcp/oauth/start", json={"connection_id": connection_id, "return_to": return_to},
                          headers=CSRF)
    assert r.status_code == 200, r.text
    q = parse_qs(urlsplit(r.json()["authorize_url"]).query)
    return q, await client.get("/mcp/oauth/callback", params={"state": q["state"][0], "code": code})


async def test_user_mode_connect_registers_client_and_waits_for_admin_link(client, idp, world, mcp_gw, oauth):
    t = await _setup(client, idp, world)
    server, _ = oauth
    body = await _connect(client, USER_MODE)
    assert body["identity_mode"] == "user" and body["status"] == "pending"
    assert "Hesabımı bağla" in body["review_note"]
    (gw_server,) = mcp_gw.servers.values()                        # kurum kimlikli sunucu yok
    assert gw_server["auth"] == "oauth2" and gw_server["client"].client_id == "dcr-client"
    assert gw_server["secret"] == "dcr-secret"
    redirect, name, scopes = server.registered[0]
    assert redirect.endswith("/api/mcp/oauth/callback") and "Jira Bulut" in name and scopes == ("read",)
    cid = UUID(body["id"])
    stored = world.mcp_oauth[cid]
    assert stored.registration == "dcr" and stored.client_secret_enc and "dcr-secret" not in stored.client_secret_enc
    audit = next(d for tid, a, _, d in world.audit if tid == t.id and a == "mcp.requested")
    assert audit["identity_mode"] == "user" and audit["oauth"] == "dcr" and "secret" not in str(audit)


async def test_admin_link_stores_token_for_self_and_reads_catalog(client, idp, world, mcp_gw, oauth):
    await _setup(client, idp, world)
    server, flows = oauth
    body = await _connect(client, USER_MODE)
    q, r = await _link(client, body["id"], return_to="/mcp?x=1")
    assert q["code_challenge_method"] == ["S256"] and q["client_id"] == ["dcr-client"]
    assert q["resource"] == ["https://mcp.example.com/v1/mcp"] and q["scope"] == ["read"]
    assert r.status_code == 303 and r.headers["location"] == "/mcp?x=1&account=connected"
    client_id, secret, code, verifier, redirect, resource = server.exchanged[0]
    assert (client_id, secret, code) == ("dcr-client", "dcr-secret", "kod-1") and len(verifier) >= 43
    sid = next(iter(mcp_gw.servers))
    assert mcp_gw.user_tokens[(sid, "u-acme")].access_token == "at-kod-1"          # kendi kimliğiyle, geçitte
    cid = UUID(body["id"])
    got = world.mcp[cid][1]
    assert got.catalog_subject == "u-acme" and got.review_note is None             # katalog onun hesabıyla
    assert [t.name for t in world.mcp_catalog[cid]] == ["izin_bakiyesi", "izin_talebi_olustur"]
    assert got.status == "pending"                                                 # katalog dışı: operatör onayı
    assert flows.items == {}                                                       # tek kullanımlık
    linked = [d for _, a, _, d in world.audit if a == "mcp.user_linked"]
    assert linked == [{"by": "u-acme"}]


async def test_state_is_single_use_and_bound_to_the_user(client, idp, world, mcp_gw, oauth):
    t = await _setup(client, idp, world)
    _, flows = oauth
    body = await _connect(client, USER_MODE)
    r = await client.post("/mcp/oauth/start", json={"connection_id": body["id"]}, headers=CSRF)
    state = parse_qs(urlsplit(r.json()["authorize_url"]).query)["state"][0]
    world.add_user(t, "u-baska", role=Role.ADMIN)
    await sign_in(client, idp, claims("u-baska"))
    r = await client.get("/mcp/oauth/callback", params={"state": state, "code": "c"})
    assert r.headers["location"] == "/?account=error&code=mcp_oauth_state_invalid"      # başkasının akışı
    assert mcp_gw.__dict__.get("user_tokens", {}) == {}
    r = await client.get("/mcp/oauth/callback", params={"state": "uydurma", "code": "c"})
    assert r.headers["location"] == "/?account=error&code=mcp_oauth_state_invalid"
    assert flows.items == {}


async def test_provider_denial_returns_to_origin_with_error(client, idp, world, mcp_gw, oauth):
    await _setup(client, idp, world)
    body = await _connect(client, USER_MODE)
    r = await client.post("/mcp/oauth/start", json={"connection_id": body["id"], "return_to": "/chat"},
                          headers=CSRF)
    state = parse_qs(urlsplit(r.json()["authorize_url"]).query)["state"][0]
    r = await client.get("/mcp/oauth/callback", params={"state": state, "error": "access_denied"})
    assert r.headers["location"] == "/chat?account=error&code=mcp_oauth_denied"


async def test_member_links_only_approved_connection_by_slug(client, idp, world, mcp_gw, resolver, oauth):
    t = await _setup(client, idp, world)
    body = await _connect(client, USER_MODE)
    await _link(client, body["id"])
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    r = await client.post("/mcp/oauth/start", json={"connection_slug": body["slug"]}, headers=CSRF)
    assert r.status_code == 404                                                   # bekleyen: üyeye görünmez
    catalog = client._transport.app.state.mcp_catalog  # type: ignore[attr-defined]
    await McpService(world, mcp_gw, resolver, catalog).review(t.id, UUID(body["id"]), approve=True, actor="operator:test")
    r = await client.post("/mcp/oauth/start", json={"connection_slug": body["slug"], "return_to": "/chat"},
                          headers=CSRF)
    state = parse_qs(urlsplit(r.json()["authorize_url"]).query)["state"][0]
    r = await client.get("/mcp/oauth/callback", params={"state": state, "code": "uye"})
    assert r.headers["location"] == "/chat?account=connected"
    sid = next(iter(mcp_gw.servers))
    assert mcp_gw.user_tokens[(sid, "u-uye")].access_token == "at-uye"
    assert world.mcp[UUID(body["id"])][1].catalog_subject == "u-acme"             # üye kataloğu değiştirmez
    r = await client.delete(f"/mcp/connections/{body['id']}/oauth", headers=CSRF)
    assert r.status_code == 204 and (sid, "u-uye") not in mcp_gw.user_tokens
    assert (sid, "u-acme") in mcp_gw.user_tokens


async def test_mixed_mode_reads_with_tenant_writes_with_user(client, idp, world, mcp_gw, resolver, oauth):
    t = await _setup(client, idp, world)
    body = await _connect(client, {**USER_MODE, "identity_mode": "mixed", "auth": "bearer", "secret": "kurum"})
    tenant_sid, user_sid = list(mcp_gw.servers)
    assert mcp_gw.servers[tenant_sid]["secret"] == "kurum" and mcp_gw.servers[user_sid]["auth"] == "oauth2"
    assert mcp_gw.servers[user_sid]["name"].endswith("_k")
    catalog = client._transport.app.state.mcp_catalog  # type: ignore[attr-defined]
    await McpService(world, mcp_gw, resolver, catalog).review(t.id, UUID(body["id"]), approve=True, actor="operator:test")
    r = await client.put(f"/mcp/connections/{body['id']}/tools",
                         json={"tools": ["izin_bakiyesi"], "write_tools": ["izin_talebi_olustur"]}, headers=CSRF)
    assert r.status_code == 200, r.text
    await _run_team_sync(world, mcp_gw, resolver, t.id)
    assert mcp_gw.team_permissions["team-acme"] == {tenant_sid: ["izin_bakiyesi"],
                                                     user_sid: ["izin_talebi_olustur"]}
    await _link(client, body["id"])
    assert (user_sid, "u-acme") in mcp_gw.user_tokens                             # belirteç yazma sunucusunda


async def test_manual_client_skips_registration(client, idp, world, mcp_gw, oauth):
    await _setup(client, idp, world)
    server, _ = oauth
    server.dcr = False
    body = await _connect(client, {**USER_MODE, "oauth_client": {"client_id": "elle", "client_secret": "s",
                                                                "scopes": ["read:jira"]}})
    stored = world.mcp_oauth[UUID(body["id"])]
    assert stored.registration == "manual" and stored.client_id == "elle" and stored.scopes == ("read:jira",)
    assert server.registered == []
    r = await client.post("/mcp/connections", json={**USER_MODE, "name": "Başka"}, headers=CSRF)
    assert r.status_code == 422 and r.json()["error"]["code"] == "mcp_oauth_registration_failed"


async def test_user_mode_closed_without_egress(client, idp, world, mcp_gw):
    await _setup(client, idp, world)
    client._transport.app.dependency_overrides.update({  # type: ignore[attr-defined]
        deps.get_mcp_oauth_server: lambda: None, deps.get_oauth_secret_box: lambda: LocalCrypto(SecretBox("t" * 40))})
    r = await client.post("/mcp/connections", json=USER_MODE, headers=CSRF)
    assert r.status_code == 422 and r.json()["error"]["code"] == "mcp_oauth_unsupported"
    assert mcp_gw.servers == {}


async def test_removed_user_tokens_are_forgotten(client, idp, world, mcp_gw, resolver, oauth):
    t = await _setup(client, idp, world)
    body = await _connect(client, USER_MODE)
    await _link(client, body["id"])
    sid = next(iter(mcp_gw.servers))
    catalog = client._transport.app.state.mcp_catalog  # type: ignore[attr-defined]
    assert world.mcp_links                                                        # kayıt (belirteç yok)
    assert await McpService(world, mcp_gw, resolver, catalog).forget_user(t.id, "u-acme") == 1
    assert (sid, "u-acme") not in mcp_gw.user_tokens and world.mcp_links == {}


async def test_my_links_counts_and_revoke_all(client, idp, world, mcp_gw, resolver, oauth):
    """KK3: Bağlı hesaplarım (her rol, belirteç yok), yönetici listesinde bağlı kişi sayısı, kurum genelinde kapat
    (bütün kullanıcı belirteçleri geçitten silinir; denetimde yalnızca sayı), üye kapatamaz."""
    t = await _setup(client, idp, world)
    body = await _connect(client, USER_MODE)
    await _link(client, body["id"])
    catalog = client._transport.app.state.mcp_catalog  # type: ignore[attr-defined]
    await McpService(world, mcp_gw, resolver, catalog).review(t.id, UUID(body["id"]), approve=True, actor="operator:test")
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    mine = (await client.get("/mcp/my-links")).json()
    assert [(m["slug"], m["linked_at"]) for m in mine] == [(body["slug"], None)]
    await _link(client, body["id"], code="uye")
    mine = (await client.get("/mcp/my-links")).json()
    assert mine[0]["linked_at"] and "token" not in str(mine)
    r = await client.post(f"/mcp/connections/{body['id']}/oauth/revoke-all", headers=CSRF)
    assert r.status_code == 403
    await sign_in(client, idp, claims("u-acme"))
    listed = {c["id"]: c for c in (await client.get("/mcp/connections")).json()}
    assert listed[body["id"]]["linked_users"] == 2
    r = await client.post(f"/mcp/connections/{body['id']}/oauth/revoke-all", headers=CSRF)
    assert r.status_code == 200 and r.json() == {"count": 2}
    assert mcp_gw.__dict__.get("user_tokens") == {}
    listed = {c["id"]: c for c in (await client.get("/mcp/connections")).json()}
    assert listed[body["id"]]["linked_users"] == 0
    revoked = [d for _, a, _, d in world.audit if a == "mcp.user_links_revoked"]
    assert revoked == [{"by": "u-acme", "count": 2}]


async def test_tenant_connection_has_no_link_count(client, idp, world, mcp_gw):
    await _setup(client, idp, world)
    r = await client.post("/mcp/connections", json={"name": "İK", "url": "https://mcp.firma.com.tr/mcp",
                                                     "auth": "bearer", "secret": "x"}, headers=CSRF)
    assert r.status_code == 201
    (listed,) = (await client.get("/mcp/connections")).json()
    assert listed["linked_users"] is None and listed["identity_mode"] == "tenant"


async def test_restricted_connection_links_only_for_its_users(client, idp, world, mcp_gw, resolver, oauth):
    """YT3 karar 5: kullanır grubu dışındaki kişi hesap bağlamayı başlatamaz — 404, görünmeyen bağlantı gibi (varlık
    sızmaz); "Bağlı hesaplarım"da da yok. Alt grup üyesi bağlar; akış sürerken erişim kalkarsa geri dönüş tamamlanmaz."""
    t = await _setup(client, idp, world)
    body = await _connect(client, USER_MODE)
    await _link(client, body["id"])                                               # yönetici kataloğu okur
    catalog = client._transport.app.state.mcp_catalog  # type: ignore[attr-defined]
    await McpService(world, mcp_gw, resolver, catalog).review(t.id, UUID(body["id"]), approve=True, actor="operator:test")
    access = f"/mcp/connections/{body['id']}/access"
    assert (await client.put(access, json={"allowed_groups": ["ik"]}, headers=CSRF)).status_code == 200
    world.add_user(t, "u-satis", role=Role.MEMBER, groups=("satis",))
    world.add_user(t, "u-ik", role=Role.MEMBER, groups=("ik/bordro",))

    await sign_in(client, idp, claims("u-satis"))
    for ref in ({"connection_id": body["id"]}, {"connection_slug": body["slug"]}):
        r = await client.post("/mcp/oauth/start", json=ref, headers=CSRF)
        assert (r.status_code, r.json()["error"]["code"]) == (404, "not_found")
    assert (await client.get("/mcp/my-links")).json() == []

    await sign_in(client, idp, claims("u-ik"))
    assert [m["slug"] for m in (await client.get("/mcp/my-links")).json()] == [body["slug"]]
    r = await client.post("/mcp/oauth/start", json={"connection_id": body["id"], "return_to": "/chat"}, headers=CSRF)
    state = parse_qs(urlsplit(r.json()["authorize_url"]).query)["state"][0]
    await sign_in(client, idp, claims("u-acme"))
    assert (await client.put(access, json={"allowed_groups": ["finans"]}, headers=CSRF)).status_code == 200
    await sign_in(client, idp, claims("u-ik"))
    r = await client.get("/mcp/oauth/callback", params={"state": state, "code": "ik"})
    assert r.headers["location"] == "/chat?account=error&code=not_found"
    assert not any(sub == "u-ik" for _, sub in mcp_gw.__dict__.get("user_tokens", {}))
