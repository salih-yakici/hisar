"""YT1: kurum realm şablonu — sistem rolleri katalogdan, şablon doldurma, şablon Keycloak'ın içe aktarma dizininde
değil (yoksa `--import-realm` onu `{{realm}}` adlı realm olarak içeri alır)."""
import json
import uuid

import httpx
import pytest

from hisar_core.config import INFRA_DIR
from hisar_core.errors import AppError
from hisar_core.permissions import CATALOG, permissions_for_role
from modules.platform.adapters.keycloak_realms import KeycloakRealms, realm_of, render, system_roles

TEMPLATE = INFRA_DIR / "keycloak-templates" / "tenant-realm.json"


def test_system_roles_follow_catalog():
    roles = system_roles()
    assert set(roles) == {"rol:owner", "rol:admin", "rol:member"}
    for role in ("owner", "admin", "member"):
        assert set(roles[f"rol:{role}"]) == set(permissions_for_role(role))
    assert len(roles["rol:owner"]) == len(CATALOG)


def test_template_renders_tenant_and_portal_key():
    realms = KeycloakRealms(None, internal_url="http://kc:8080", public_url="http://kc.test", template=TEMPLATE,
                            sign_assertion=None, portal_jwks=lambda: {"keys": [{"kid": "portal-client-v1"}]},
                            portal_url="https://portal.test", backchannel_logout="http://portal-api/bl")
    tid = uuid.uuid4()
    rep = realms.desired("acme", tid, "ACME")
    assert rep["realm"] == realm_of("acme") == "t-acme" and rep["attributes"]["hisar.tenant_id"] == str(tid)
    assert "{{" not in json.dumps(rep) and not any(k.startswith("_") for k in rep)
    portal = next(c for c in rep["clients"] if c["clientId"] == "hisar-portal")
    assert portal["clientAuthenticatorType"] == "client-jwt" and portal["redirectUris"][0].startswith("https://portal")
    assert json.loads(portal["attributes"]["jwks.string"])["keys"][0]["kid"] == "portal-client-v1"
    claim = next(m for m in portal["protocolMappers"] if m["name"] == "tenant_id")["config"]["claim.value"]
    assert claim == str(tid) and rep["registrationAllowed"] is False and rep["organizationsEnabled"] is False
    # Kurum belirteci (SG F2 §10): portalın erişim belirteci hedef kitleyi ve izinleri taşır; değişim kapalı
    mappers = {m["name"]: m["config"] for m in portal["protocolMappers"]}
    assert mappers["aud-hisar-internal"]["included.client.audience"] == "hisar-internal"
    assert mappers["permissions"]["usermodel.clientRoleMapping.clientId"] == "hisar-portal"
    assert portal["attributes"]["standard.token.exchange.enabled"] == "false"


def test_render_keeps_types_and_drops_comments():
    assert render({"_x": 1, "a": "{{l}}", "b": "x-{{s}}"}, {"l": [1, 2], "s": "y"}) == {"a": [1, 2], "b": "x-y"}


def test_template_is_not_in_keycloak_import_dir():
    imported = sorted(p.name for p in (INFRA_DIR / "keycloak").glob("*.json"))
    assert imported == ["realm-hisar-ops.json", "realm-hisar.json"]


def test_portal_jwks_read_once_per_instance():
    calls = []
    realms = KeycloakRealms(None, internal_url="http://kc:8080", public_url="http://kc.test", template=TEMPLATE,
                            sign_assertion=None, portal_jwks=lambda: calls.append(1) or {"keys": []},
                            portal_url="https://portal.test", backchannel_logout="http://portal-api/bl")
    for slug in ("a1", "b2", "c3"):
        realms.desired(slug, uuid.uuid4(), slug)
    assert len(calls) == 1


def test_provisioner_uses_lightweight_token():
    # Realm başına yönetici rolü belirtece girerse ~130 realm'de üstbilgi sınırı aşılır (HTTP 431, ölçüldü)
    script = (INFRA_DIR / "keycloak" / "ensure-provisioner.sh").read_text()
    assert '"client.use.lightweight.access.token.enabled":"true"' in script


async def test_realm_user_ops_reach_keycloak_with_provisioner_token():
    """KeycloakRealmUserOps'un bütün alt sınıfları yönetim çağrısını gerçekten yapar (temizlikte silinen `_admin` gerilemesi
    sunucuda NotImplementedError vermişti)."""
    from modules.platform.adapters.keycloak_realm_admin import KeycloakRealmUsers
    from modules.platform.adapters.keycloak_realm_users import KeycloakRealmUserOps

    for cls in (KeycloakRealms, KeycloakRealmUsers):
        assert cls._admin is not KeycloakRealmUserOps._admin, cls
    seen = []

    def handler(request):
        if request.url.path.endswith("/token"):
            return httpx.Response(200, json={"access_token": "prov", "expires_in": 60})
        seen.append((request.url.path, request.headers["authorization"]))
        return httpx.Response(200, json={"id": "kc-1"})

    async def sign(claims):
        return "imzali"
    realms = KeycloakRealms(httpx.AsyncClient(transport=httpx.MockTransport(handler)), internal_url="http://kc:8080",
                            public_url="http://kc.test", template=TEMPLATE, sign_assertion=sign,
                            portal_jwks=lambda: {"keys": []}, portal_url="https://portal.test",
                            backchannel_logout="http://portal-api/bl")
    assert await realms.has_user("acme", "kc-1") is True
    assert seen == [("/admin/realms/t-acme/users/kc-1", "Bearer prov")]


async def test_sync_gives_realm_admin_client_role_management():
    """YT2: kurum rolü bileşik istemci rolü — yönetim kimliği istemci rollerini yönetebilmeli (manage-clients); var
    olan realm'de kc-sync-realms eksik yetkiyi ekler, olanı yeniden eklemez."""
    from modules.platform.adapters.keycloak_realms import ADMIN_CLIENT_ROLES
    assert {"manage-users", "view-clients", "manage-clients"} <= set(ADMIN_CLIENT_ROLES)
    assert "manage-identity-providers" in ADMIN_CLIENT_ROLES and "realm-admin" not in ADMIN_CLIENT_ROLES   # YT2 K7
    added = []

    def handler(request):
        path = request.url.path
        if path.endswith("/token"):
            return httpx.Response(200, json={"access_token": "prov", "expires_in": 60})
        if path.endswith("/default-client-scopes"):
            return httpx.Response(200, json=[{"id": "s-admin", "name": "kc-admin-api"}])
        if path.endswith("/clients"):
            return httpx.Response(200, json=[{"id": request.url.params["clientId"] + "-id"}])
        if path.endswith("/service-account-user"):
            return httpx.Response(200, json={"id": "sa-1"})
        if path.endswith("/clients/realm-management-id/roles"):
            return httpx.Response(200, json=[{"id": f"r-{n}", "name": n} for n in (*ADMIN_CLIENT_ROLES, "realm-admin")])
        if path.endswith("/role-mappings/clients/realm-management-id") and request.method == "GET":
            return httpx.Response(200, json=[{"id": "r-manage-users", "name": "manage-users"}])
        added.extend(r["name"] for r in json.loads(request.content))
        return httpx.Response(204)

    async def sign(claims):
        return "imzali"
    realms = KeycloakRealms(httpx.AsyncClient(transport=httpx.MockTransport(handler)), internal_url="http://kc:8080",
                            public_url="http://kc.test", template=TEMPLATE, sign_assertion=sign,
                            portal_jwks=lambda: {"keys": []}, portal_url="https://portal.test",
                            backchannel_logout="http://portal-api/bl")
    assert await realms._sync_admin_client("t-acme") == [f"yönetim istemcisi: +{len(ADMIN_CLIENT_ROLES) - 1}"]
    assert set(added) == set(ADMIN_CLIENT_ROLES) - {"manage-users"} and "realm-admin" not in added


async def test_sync_keeps_client_mappers_to_the_template():
    """YT2 K7: şablondan çıkan istemci eşleyicisi (`idp_groups`) var olan realm'den silinir, eksik olan eklenir.
    YT3 K4: şablondan ayrışan eşleyici (`groups` `full.path=false`) şablona döner, şablonda olmayan ayarı korunur;
    şablonla aynı olana dokunulmaz."""
    calls, puts = [], []

    def handler(request):
        if request.url.path.endswith("/token"):
            return httpx.Response(200, json={"access_token": "prov", "expires_in": 60})
        calls.append((request.method, request.url.path.rsplit("/", 1)[-1]))
        if request.method == "PUT":
            puts.append(json.loads(request.content))
        if request.method != "GET":
            return httpx.Response(204 if request.method in ("DELETE", "PUT") else 201)
        same = {**permissions, "id": "m3"}
        old = {**groups, "id": "m1", "config": {**groups["config"], "full.path": "false", "yerel": "x"}}
        return httpx.Response(200, json=[old, {"id": "m2", "name": "idp_groups"}, same])

    async def sign(claims):
        return "imzali"
    realms = KeycloakRealms(httpx.AsyncClient(transport=httpx.MockTransport(handler)), internal_url="http://kc:8080",
                            public_url="http://kc.test", template=TEMPLATE, sign_assertion=sign,
                            portal_jwks=lambda: {"keys": []}, portal_url="https://portal.test",
                            backchannel_logout="http://portal-api/bl")
    portal = next(c for c in realms.desired("acme", uuid.uuid4(), "Acme")["clients"] if c["clientId"] == "hisar-portal")
    assert "idp_groups" not in {m["name"] for m in portal["protocolMappers"]}
    groups, permissions = (next(m for m in portal["protocolMappers"] if m["name"] == n) for n in ("groups", "permissions"))
    changes = await realms._sync_mappers("t-acme", "c1", portal)
    assert "eşleyici kalktı: hisar-portal/idp_groups" in changes
    assert ("DELETE", "m2") in calls and ("DELETE", "m1") not in calls
    assert "eşleyici güncellendi: hisar-portal/groups" in changes and ("PUT", "m1") in calls
    assert puts == [{**groups, "id": "m1", "config": {**groups["config"], "yerel": "x"}}]
    assert puts[0]["config"]["full.path"] == "true"
    assert ("PUT", "m3") not in calls                                                        # şablonla aynı
    assert sum(1 for m, _ in calls if m == "POST") == len(portal["protocolMappers"]) - 2     # groups, permissions var


def _realms_with(handler):
    async def sign(claims):
        return "imzali"
    return KeycloakRealms(httpx.AsyncClient(transport=httpx.MockTransport(handler)), internal_url="http://kc:8080",
                          public_url="http://kc.test", template=TEMPLATE, sign_assertion=sign,
                          portal_jwks=lambda: {"keys": []}, portal_url="https://portal.test",
                          backchannel_logout="http://portal-api/bl")


async def test_realm_attribute_read_and_merged_write():
    """RS: işaret realm özniteliğinde; yazarken var olan öznitelikler korunur (Keycloak gönderilmeyeni siler)."""
    attributes, puts = {"hisar.tenant_id": "t1"}, []

    def handler(request):
        if request.url.path.endswith("/token"):
            return httpx.Response(200, json={"access_token": "prov", "expires_in": 60})
        assert request.url.path == "/admin/realms/t-acme"
        if request.method == "PUT":
            puts.append(json.loads(request.content))
            return httpx.Response(204)
        return httpx.Response(200, json={"realm": "t-acme", "attributes": attributes})

    realms = _realms_with(handler)
    assert await realms.realm_attribute("acme", "hisar.default_roles") is None
    await realms.set_realm_attribute("acme", "hisar.default_roles", "1")
    assert puts == [{"realm": "t-acme", "attributes": {"hisar.tenant_id": "t1", "hisar.default_roles": "1"}}]
    attributes["hisar.default_roles"] = "1"
    assert await realms.realm_attribute("acme", "hisar.default_roles") == "1"


async def test_sync_keeps_realm_attributes_not_in_template():
    """RS: şablon eşitlemesi realm özniteliklerini birleştirir — hazır rol işareti kc-sync-realms'te kaybolmaz."""
    puts = []

    def handler(request):
        if request.url.path.endswith("/token"):
            return httpx.Response(200, json={"access_token": "prov", "expires_in": 60})
        if request.url.path == "/admin/realms/t-acme":
            if request.method == "PUT":
                puts.append(json.loads(request.content))
                raise RuntimeError("yeter")
            return httpx.Response(200, json={"attributes": {"hisar.default_roles": "1", "hisar.tenant_id": "eski"}})
        return httpx.Response(404)

    realms = _realms_with(handler)
    tid = uuid.uuid4()
    with pytest.raises(RuntimeError):                    # PUT'tan sonrası bu testin konusu değil
        await realms._sync(realms.desired("acme", tid, "Acme"))
    assert puts[0]["attributes"] == {"hisar.default_roles": "1", "hisar.tenant_id": str(tid)}


BUILT_IN_SCOPES = [{"id": f"s-{n}", "name": n} for n in ("basic", "roles", "service_account")]
ADMIN_API_SCOPE = {"id": "s-admin", "name": "kc-admin-api"}


def _scope_server(assigned, realm_scopes):
    """Yönetim istemcisinin rolleri tam; istemci ve realm kapsamları verilen gibi. Yazılan çağrılar `writes`'ta."""
    from modules.platform.adapters.keycloak_realms import ADMIN_CLIENT_ROLES
    writes = []

    def handler(request):
        path = request.url.path
        if path.endswith("/token"):
            return httpx.Response(200, json={"access_token": "prov", "expires_in": 60})
        if request.method != "GET":
            writes.append((request.method, path))
            return httpx.Response(204)
        if path.endswith("/default-client-scopes"):
            return httpx.Response(200, json=assigned)
        if path.endswith("/client-scopes"):
            return httpx.Response(200, json=realm_scopes)
        if path.endswith("/clients"):
            return httpx.Response(200, json=[{"id": request.url.params["clientId"] + "-id"}])
        if path.endswith("/service-account-user"):
            return httpx.Response(200, json={"id": "sa-1"})
        return httpx.Response(200, json=[{"id": f"r-{n}", "name": n} for n in ADMIN_CLIENT_ROLES])
    return handler, writes


async def test_sync_adds_missing_admin_api_scope_to_realm_admin_only():
    """DIS-1: Keycloak 26.8 yönetim API'si belirteçte `kc-admin-api` ister; yalnız `hisar-realm-admin`'e, istemci
    düzeyinde ve ayrı uçla eklenir (istemci PUT'u kapsamı uygulamaz)."""
    handler, writes = _scope_server(BUILT_IN_SCOPES, [*BUILT_IN_SCOPES, ADMIN_API_SCOPE])
    assert await _realms_with(handler)._sync_admin_client("t-acme") == ["yönetim istemcisi: kapsam kc-admin-api"]
    assert writes == [("PUT", "/admin/realms/t-acme/clients/hisar-realm-admin-id/default-client-scopes/s-admin")]


async def test_sync_is_silent_when_admin_api_scope_is_assigned():
    handler, writes = _scope_server([*BUILT_IN_SCOPES, ADMIN_API_SCOPE], [*BUILT_IN_SCOPES, ADMIN_API_SCOPE])
    assert await _realms_with(handler)._sync_admin_client("t-acme") == [] and writes == []


async def test_sync_fails_when_realm_has_no_admin_api_scope():
    handler, writes = _scope_server(BUILT_IN_SCOPES, BUILT_IN_SCOPES)
    with pytest.raises(AppError) as e:
        await _realms_with(handler)._sync_admin_client("t-acme")
    assert e.value.code == "identity_unavailable" and "kc-admin-api" in e.value.message and writes == []


def test_template_does_not_list_client_scopes():
    """Oluşturmada verilen liste yerleşik kapsamların yerine geçer, realm listesi bütün istemcilere yayılır."""
    text = TEMPLATE.read_text(encoding="utf-8")
    assert "ClientScopes" not in text and "kc-admin-api" not in text


async def test_setup_email_verifies_address_and_sets_password():
    """DIS-1: Keycloak 26.8 adresi yalnız `VERIFY_EMAIL` eylemiyle doğrular; tek e-posta iki eylemi taşır."""
    sent = []

    def handler(request):
        if request.url.path.endswith("/token"):
            return httpx.Response(200, json={"access_token": "prov", "expires_in": 60})
        sent.append((request.method, request.url.path, json.loads(request.content)))
        return httpx.Response(204)
    await _realms_with(handler).send_setup_email("acme", "kc-1")
    assert sent == [("PUT", "/admin/realms/t-acme/users/kc-1/execute-actions-email",
                     ["VERIFY_EMAIL", "UPDATE_PASSWORD"])]
