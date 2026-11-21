"""YT1: kurum realm şablonu — sistem rolleri katalogdan, şablon doldurma, şablon Keycloak'ın içe aktarma dizininde
değil (yoksa `--import-realm` onu `{{realm}}` adlı realm olarak içeri alır)."""
import json
import uuid

import httpx
import pytest

from hisar_core.config import INFRA_DIR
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
    """RealmUserOps'un bütün alt sınıfları yönetim çağrısını gerçekten yapar (temizlikte silinen `_admin` gerilemesi
    sunucuda NotImplementedError vermişti)."""
    from modules.platform.adapters.keycloak_realm_admin import KeycloakRealmUsers
    from modules.platform.adapters.keycloak_realm_users import RealmUserOps

    for cls in (KeycloakRealms, KeycloakRealmUsers):
        assert cls._admin is not RealmUserOps._admin, cls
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


async def test_seed_roles_once_with_realm_marker():
    """RS: işaret yoksa kurumda adı olmayan roller açılır, işaret realm özniteliklerine eklenir (var olanlar korunur);
    işaret varsa hiçbir rol çağrısı yapılmaz."""
    from modules.platform.domain.roles import TenantRole
    attributes, posted, puts = {"hisar.tenant_id": "t1"}, [], []

    def handler(request):
        path, method = request.url.path, request.method
        if path.endswith("/token"):
            return httpx.Response(200, json={"access_token": "prov", "expires_in": 60})
        if path == "/admin/realms/t-acme":
            if method == "PUT":
                puts.append(json.loads(request.content))
                return httpx.Response(204)
            return httpx.Response(200, json={"realm": "t-acme", "attributes": attributes})
        if path.endswith("/clients"):
            return httpx.Response(200, json=[{"id": "portal-id"}])
        if path.endswith("/clients/portal-id/roles") and method == "GET":
            return httpx.Response(200, json=[{"name": "rol:owner"}, {"name": "rol:k-var"}])
        if path.endswith("/clients/portal-id/roles") and method == "POST":
            posted.append(json.loads(request.content)["name"])
            return httpx.Response(201)
        if path.endswith("/composites") and method == "GET":
            return httpx.Response(200, json=[])
        return httpx.Response(200, json=[{"id": "p", "name": "conversations.chat.use"}]) if method == "GET" \
            else httpx.Response(204)

    realms = _realms_with(handler)
    roles = (TenantRole("rol:k-var", "Var", "", frozenset({"conversations.chat.use"})),
             TenantRole("rol:k-yeni", "Yeni", "", frozenset({"conversations.chat.use"})))
    assert await realms.seed_roles("acme", roles, "hisar.default_roles", "1") == ["rol:k-yeni"]
    assert posted == ["rol:k-yeni"]
    assert puts == [{"realm": "t-acme", "attributes": {"hisar.tenant_id": "t1", "hisar.default_roles": "1"}}]
    attributes["hisar.default_roles"] = "1"
    posted.clear()
    assert await realms.seed_roles("acme", roles, "hisar.default_roles", "1") == [] and posted == []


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
