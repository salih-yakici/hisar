"""YT2 adım 2: kurum realm'inde rol ve grup işlemleri — Keycloak yönetim API'sinin yanıt biçimiyle (MockTransport).

Sahte Keycloak yalnızca kullandığımız uçları ve biçimi taklit eder: istemci rolleri (`RoleRepresentation`: id, name,
description, composite, clientRole, containerId, attributes), gruplar (`GroupRepresentation`: id, name, path,
subGroupCount, clientRoles {clientId: [ad]}), kullanıcı (`UserRepresentation` kısa biçim), rol eşlemeleri.
"""
import json
import uuid

import httpx
import pytest

from hisar_core.errors import AppError
from hisar_core.permissions import Perm
from modules.platform.adapters.keycloak_realm_admin import KeycloakRealmUsers
from modules.platform.domain.roles import TenantRole

REALM, CID = "t-acme", "c-portal"
P1, P2, P3 = Perm.CHAT_USE.value, Perm.ASSISTANTS_VIEW.value, Perm.ASSISTANTS_MANAGE.value


class FakeKeycloak:
    """Kurum realm'inin yönetim API'si (yalnızca bu adaptörün çağırdıkları)."""

    def __init__(self) -> None:
        self.roles: dict[str, dict] = {}
        self.composites: dict[str, set[str]] = {}
        self.groups: dict[str, dict] = {}                     # id → temsil
        self.members: dict[str, set[str]] = {}                # grup id → sub
        self.user_roles: dict[str, set[str]] = {"kc-ali": set(), "kc-ayse": set()}
        self.group_roles: dict[str, set[str]] = {}
        self.calls: list[tuple[str, str]] = []
        self.idp: dict | None = None                          # kurum sağlayıcısı (IdentityProviderRepresentation)
        self.idp_mappers: dict[str, dict] = {}                # id → IdentityProviderMapperRepresentation
        for name in (P1, P2, P3):
            self._add_role(name, composite=False)
        self._add_role("rol:member", composite=True)
        self.composites["rol:member"] = {P1, P2}

    def _add_role(self, name: str, composite: bool, description: str = "", attributes: dict | None = None) -> None:
        self.roles[name] = {"id": f"r-{name}", "name": name, "description": description, "composite": composite,
                            "clientRole": True, "containerId": CID, "attributes": attributes or {}}

    def _brief(self, name: str) -> dict:
        rep = dict(self.roles[name])
        rep.pop("attributes")
        return rep

    def _path(self, gid: str) -> str:
        g = self.groups[gid]
        return f"{self._path(g['parent'])}/{g['name']}" if g.get("parent") else f"/{g['name']}"

    def _children(self, parent: str | None) -> list[str]:
        return [g for g, rep in self.groups.items() if rep.get("parent") == parent]

    def _group_rep(self, gid: str, full: bool) -> dict:
        g = {"id": gid, "name": self.groups[gid]["name"], "path": self._path(gid),
             "subGroupCount": len(self._children(gid)), "subGroups": []}
        if full:
            g |= {"attributes": {}, "realmRoles": [], "clientRoles": (
                {"hisar-portal": sorted(self.group_roles.get(gid, ()))} if self.group_roles.get(gid) else {})}
        return g

    def _effective(self, names: set[str]) -> set[str]:
        out = set(names)
        for n in names:
            out |= self.composites.get(n, set())
        return out

    def __call__(self, request: httpx.Request) -> httpx.Response:     # tek yönlendirme tablosu, bölüm başına yardımcı
        method, path = request.method, request.url.path
        self.calls.append((method, path))
        if path.endswith("/token"):
            return httpx.Response(200, json={"access_token": "adm", "expires_in": 60})
        params = request.url.params
        body = json.loads(request.content) if request.content else None
        base = f"/admin/realms/{REALM}"
        rest = path.removeprefix(base)
        for route in (self._role_routes, self._group_routes, self._user_routes, self._idp_routes):
            response = route(method, rest, body, params, request)
            if response is not None:
                return response
        return httpx.Response(500, json={"error": f"beklenmeyen çağrı {method} {rest}"})

    def _role_routes(self, method: str, rest: str, body, params, request: httpx.Request) -> httpx.Response | None:
        if rest == "/clients":
            return httpx.Response(200, json=[{"id": CID, "clientId": params["clientId"]}])
        roles = f"/clients/{CID}/roles"
        if rest == roles and method == "GET":
            full = params.get("briefRepresentation") == "false"
            return httpx.Response(200, json=[r if full else self._brief(n) for n, r in self.roles.items()])
        if rest == roles and method == "POST":
            if body["name"] in self.roles:
                return httpx.Response(409, json={"errorMessage": "Role with name exists"})
            self._add_role(body["name"], body.get("composite", False), body.get("description", ""),
                           body.get("attributes"))
            return httpx.Response(201, headers={"Location": f"{request.url}/{body['name']}"})
        if rest.startswith(roles + "/"):
            name, _, tail = rest.removeprefix(roles + "/").partition("/")
            return self._role_item(method, name, tail, body)
        return None

    def _role_item(self, method: str, name: str, tail: str, body) -> httpx.Response | None:
        if name not in self.roles:
            return httpx.Response(404, json={"error": "Could not find role"})
        if tail == "" and method == "GET":
            return httpx.Response(200, json=self.roles[name])
        if tail == "" and method == "PUT":
            self.roles[name] |= {"description": body["description"], "attributes": body["attributes"]}
            return httpx.Response(204)
        if tail == "" and method == "DELETE":
            del self.roles[name]
            return httpx.Response(204)
        if tail == "composites":
            have = self.composites.setdefault(name, set())
            if method == "GET":
                return httpx.Response(200, json=[self._brief(n) for n in sorted(have)])
            names = {r["name"] for r in body}
            have.update(names) if method == "POST" else have.difference_update(names)
            return httpx.Response(204)
        if tail == "users":
            holders = [u for u, rs in self.user_roles.items() if name in rs]
            return httpx.Response(200, json=[{"id": u, "username": u} for u in holders])
        if tail == "groups":
            return httpx.Response(200, json=[self._group_rep(g, False) for g, rs in self.group_roles.items()
                                             if name in rs])
        return None

    def _group_routes(self, method: str, rest: str, body, params, request: httpx.Request) -> httpx.Response | None:
        if rest.startswith("/group-by-path/"):
            wanted = "/" + rest.removeprefix("/group-by-path/")
            found = next((g for g in self.groups if self._path(g) == wanted), None)
            if found is None:
                return httpx.Response(404, json={"error": "Group path does not exist"})
            return httpx.Response(200, json=self._group_rep(found, True))
        if rest == "/groups" and method == "GET":              # yalnızca kök gruplar (alt gruplar children'da)
            full = params.get("briefRepresentation") == "false"
            return httpx.Response(200, json=[self._group_rep(g, full) for g in self._children(None)])
        if rest == "/groups" and method == "POST":
            return self._create_group(None, body["name"], request)
        if rest.startswith("/groups/"):
            gid, _, tail = rest.removeprefix("/groups/").partition("/")
            return self._group_item(method, gid, tail, body, request)
        return None

    def _group_item(self, method: str, gid: str, tail: str, body, request: httpx.Request) -> httpx.Response | None:
        if tail == "children" and method == "GET":
            return httpx.Response(200, json=[self._group_rep(g, True) for g in self._children(gid)])
        if tail == "children" and method == "POST":
            return self._create_group(gid, body["name"], request)
        if tail == "" and method == "DELETE":                # alt gruplarıyla birlikte (Keycloak)
            doomed = [g for g in self.groups if self._path(g).startswith(self._path(gid) + "/")] + [gid]
            for g in doomed:
                self.groups.pop(g), self.members.pop(g, None), self.group_roles.pop(g, None)
            return httpx.Response(204)
        if tail == "members":
            return httpx.Response(200, json=[{"id": u, "username": u} for u in sorted(self.members.get(gid, ()))])
        if tail == f"role-mappings/clients/{CID}":
            have = self.group_roles.setdefault(gid, set())
            if method == "GET":
                return httpx.Response(200, json=[self._brief(n) for n in sorted(have)])
            names = {r["name"] for r in body}
            have.update(names) if method == "POST" else have.difference_update(names)
            return httpx.Response(204)
        if tail == f"role-mappings/clients/{CID}/composite":
            eff = self._effective(self.group_roles.get(gid, set()))
            return httpx.Response(200, json=[self._brief(n) for n in sorted(eff)])
        return None

    def _user_routes(self, method: str, rest: str, body, params, request: httpx.Request) -> httpx.Response | None:
        if rest.startswith("/users/"):
            sub, _, tail = rest.removeprefix("/users/").partition("/")
            if tail == "logout":
                return httpx.Response(204)
            if tail == "groups":
                return httpx.Response(200, json=[self._group_rep(g, False) for g, m in self.members.items()
                                                 if sub in m])
            if tail.startswith("groups/"):
                gid = tail.removeprefix("groups/")
                members = self.members.setdefault(gid, set())
                members.add(sub) if method == "PUT" else members.discard(sub)
                return httpx.Response(204)
            if tail == f"role-mappings/clients/{CID}":
                have = self.user_roles[sub]
                if method == "GET":
                    return httpx.Response(200, json=[self._brief(n) for n in sorted(have)])
                names = {r["name"] for r in body}
                have.update(names) if method == "POST" else have.difference_update(names)
                return httpx.Response(204)
            if tail == f"role-mappings/clients/{CID}/composite":
                names = set(self.user_roles[sub]) | {"rol:member"}           # varsayılan rol (default-roles-…)
                for gid, m in self.members.items():
                    if sub in m:
                        names |= self.group_roles.get(gid, set())
                return httpx.Response(200, json=[self._brief(n) for n in sorted(self._effective(names))])
        return None

    def _idp_routes(self, method: str, rest: str, body, params, request: httpx.Request) -> httpx.Response | None:
        if rest == "/identity-provider/instances" and method == "POST":
            self.idp = body
            return httpx.Response(201)
        if rest.startswith("/identity-provider/instances/sso-acme"):
            return self._idp(method, rest.removeprefix("/identity-provider/instances/sso-acme"), body)
        return None

    def _create_group(self, parent: str | None, name: str, request: httpx.Request) -> httpx.Response:
        if any(self.groups[g]["name"] == name for g in self._children(parent)):
            return httpx.Response(409, json={"errorMessage": "Sibling group named exists."})
        gid = str(uuid.uuid4())
        self.groups[gid] = {"name": name, "parent": parent}
        return httpx.Response(201, headers={"Location": f"{request.url}/{gid}"})

    def _idp(self, method: str, tail: str, body) -> httpx.Response:
        if self.idp is None:
            return httpx.Response(404, json={"error": "Could not find identity provider"})
        if tail == "" and method == "PUT":
            self.idp = body
            return httpx.Response(204)
        if tail == "":
            return httpx.Response(200, json=self.idp)
        if tail == "/mappers" and method == "GET":
            return httpx.Response(200, json=list(self.idp_mappers.values()))
        if tail == "/mappers" and method == "POST":
            mid = str(uuid.uuid4())
            self.idp_mappers[mid] = {**body, "id": mid}
            return httpx.Response(201)
        if tail.startswith("/mappers/") and method == "DELETE":
            self.idp_mappers.pop(tail.removeprefix("/mappers/"), None)
            return httpx.Response(204)
        return httpx.Response(500, json={"error": f"beklenmeyen çağrı {method} {tail}"})


@pytest.fixture
def kc():
    return FakeKeycloak()


@pytest.fixture
def ops(kc):
    async def sign(claims):
        return "imzali"
    return KeycloakRealmUsers(httpx.AsyncClient(transport=httpx.MockTransport(kc)), internal_url="http://kc:8080",
                              public_url="http://kc.test", portal_url="https://portal.test", sign_assertion=sign)


async def test_role_crud_keeps_display_name_and_permissions(ops, kc):
    await ops.create_role("acme", TenantRole("rol:k-finans", "Finans", "Raporları okur", frozenset({P1, P2})))
    assert kc.roles["rol:k-finans"]["composite"] and kc.roles["rol:k-finans"]["attributes"] == {
        "display_name": ["Finans"]}
    role = await ops.role("acme", "rol:k-finans")
    assert (role.display_name, role.description, role.permissions) == ("Finans", "Raporları okur", {P1, P2})
    await ops.update_role("acme", TenantRole("rol:k-finans", "Finans ekibi", "", frozenset({P2, P3})))
    assert kc.composites["rol:k-finans"] == {P2, P3}
    listed = {r.name: r for r in await ops.list_roles("acme")}
    assert set(listed) == {"rol:member", "rol:k-finans"}               # izin rolleri rol listesinde değil
    assert listed["rol:k-finans"].display_name == "Finans ekibi" and listed["rol:member"].system
    await ops.delete_role("acme", "rol:k-finans")
    assert await ops.role("acme", "rol:k-finans") is None and "rol:k-finans" not in kc.roles
    await ops.delete_role("acme", "rol:k-finans")                    # yeniden silme sessiz (404)


async def test_existing_role_is_a_conflict_and_permission_name_is_not_a_role(ops):
    await ops.create_role("acme", TenantRole("rol:k-a", "A", "", frozenset()))
    with pytest.raises(AppError) as exc:
        await ops.create_role("acme", TenantRole("rol:k-a", "A", "", frozenset()))
    assert exc.value.code == "role_exists"
    assert await ops.role("acme", P1) is None


async def test_grant_revoke_and_holders(ops, kc):
    await ops.create_role("acme", TenantRole("rol:k-a", "A", "", frozenset({P3})))
    await ops.grant_role("acme", "kc-ali", "rol:k-a")
    assert await ops.user_roles("acme", "kc-ali") == {"rol:k-a"}
    await ops.create_group("acme", "finans")
    await ops.set_group_roles("acme", "finans", ("rol:k-a",))
    assert await ops.role_holders("acme", "rol:k-a") == (["kc-ali"], ["finans"])
    await ops.revoke_role("acme", "kc-ali", "rol:k-a")
    await ops.revoke_role("acme", "kc-ali", "rol:k-a")              # yoksa çağrı yok
    assert await ops.user_roles("acme", "kc-ali") == frozenset()
    assert sum(1 for m, p in kc.calls if m == "DELETE" and p.endswith(f"/users/kc-ali/role-mappings/clients/{CID}")) == 1


async def test_set_role_keeps_custom_roles(ops, kc):
    """Sistem rolü değişince yalnızca sistem rolleri düşer; kurum rolleri (`rol:k-*`) kalır."""
    kc._add_role("rol:admin", composite=True)
    await ops.create_role("acme", TenantRole("rol:k-a", "A", "", frozenset()))
    kc.user_roles["kc-ali"] = {"rol:member", "rol:k-a"}
    assert await ops.set_role("acme", "kc-ali", "admin") is True
    assert kc.user_roles["kc-ali"] == {"rol:admin", "rol:k-a"}


async def test_group_crud_membership_and_roles(ops, kc):
    await ops.create_group("acme", "finans")
    with pytest.raises(AppError) as exc:
        await ops.create_group("acme", "finans")
    assert exc.value.code == "group_exists"
    await ops.create_role("acme", TenantRole("rol:k-a", "A", "", frozenset({P3})))
    await ops.set_group_roles("acme", "finans", ("rol:k-a",))
    await ops.add_member("acme", "finans", "kc-ayse")
    assert [g.name for g in await ops.list_groups("acme")] == ["finans"]
    assert (await ops.group("acme", "finans")).roles == ("rol:k-a",)
    assert await ops.group_members("acme", "finans") == ["kc-ayse"]
    assert await ops.user_groups("acme", "kc-ayse") == ("finans",)
    assert await ops.group_permissions("acme", "finans") == {P3}
    await ops.set_group_roles("acme", "finans", ())
    assert (await ops.group("acme", "finans")).roles == ()
    await ops.remove_member("acme", "finans", "kc-ayse")
    assert await ops.user_groups("acme", "kc-ayse") == ()
    await ops.delete_group("acme", "finans")
    assert await ops.group("acme", "finans") is None and await ops.list_groups("acme") == []


async def test_group_tree_by_path(ops, kc):
    """YT3 K4: alt grup üst grubun children'ına, ad tam yol (baştaki / yok); silme alt gruplarla."""
    await ops.create_group("acme", "departman")
    await ops.create_group("acme", "departman/finans")
    await ops.create_group("acme", "departman/finans/muhasebe")
    await ops.create_group("acme", "finans")                               # kökte aynı ad: ayrı grup
    with pytest.raises(AppError) as exc:
        await ops.create_group("acme", "yok/alt")
    assert exc.value.code == "group_not_found"
    with pytest.raises(AppError) as exc:
        await ops.create_group("acme", "departman/finans")
    assert exc.value.code == "group_exists"
    assert [g.name for g in await ops.list_groups("acme")] == [
        "departman", "departman/finans", "departman/finans/muhasebe", "finans"]
    assert (await ops.group("acme", "departman/finans")).parent == "departman"
    await ops.add_member("acme", "departman/finans/muhasebe", "kc-ayse")
    assert await ops.user_groups("acme", "kc-ayse") == ("departman/finans/muhasebe",)
    assert await ops.group_members("acme", "departman/finans") == []          # doğrudan üyeler
    await ops.delete_group("acme", "departman/finans")
    assert [g.name for g in await ops.list_groups("acme")] == ["departman", "finans"]
    assert await ops.user_groups("acme", "kc-ayse") == ()


async def test_unknown_group_is_404(ops):
    for call in (ops.add_member("acme", "yok", "kc-ali"), ops.group_members("acme", "yok"),
                 ops.set_group_roles("acme", "yok", ())):
        with pytest.raises(AppError) as exc:
            await call
        assert exc.value.code == "group_not_found"


async def test_access_sources_read_direct_group_and_default_roles(ops, kc):
    await ops.create_role("acme", TenantRole("rol:k-a", "A", "", frozenset({P3})))
    await ops.create_group("acme", "finans")
    await ops.set_group_roles("acme", "finans", ("rol:k-a",))
    await ops.add_member("acme", "finans", "kc-ali")
    kc.user_roles["kc-ali"] = {P1}                                   # doğrudan izin rolü (elle verilmiş)
    src = await ops.access_sources("acme", "kc-ali")
    assert src.direct == (P1,) and [(g.name, g.roles) for g in src.groups] == [("finans", ("rol:k-a",))]
    assert {"rol:member", "rol:k-a", P1, P2, P3} <= src.effective
    assert src.role_permissions == {"rol:k-a": {P3}, "rol:member": {P1, P2}}


async def test_sso_group_mapping_writes_keycloak_advanced_group_mappers(ops, kc):
    """YT2 K7: grup başına, değer başına bir Keycloak "Advanced Claim to Group" eşleyicisi; sağlayıcının e-posta
    eşleyicisine ve başka grupların eşleyicisine dokunulmaz; grup talebi sağlayıcının onaylı kaydından."""
    from modules.platform.domain.sso_groups import SsoLink, value_rules
    assert await ops.sso_link("acme") is None                                    # sağlayıcı yok
    with pytest.raises(AppError) as exc:
        await ops.set_group_sso_rules("acme", "finans", SsoLink("oidc", "groups"), value_rules("groups", ("x",)))
    assert exc.value.code == "sso_not_live"
    await ops.set_group_sso_rules("acme", "finans", None, ())                   # grup silinirken: sessiz
    kc.idp = {"alias": "sso-acme", "providerId": "oidc", "config": {"hisar.groupClaim": "groups"}}
    kc.idp_mappers["e"] = {"id": "e", "name": "email", "identityProviderMapper": "oidc-user-attribute-idp-mapper",
                           "config": {"claim": "email", "user.attribute": "email"}}
    link = await ops.sso_link("acme")
    assert link is not None and link.claim == "groups" and link.protocol == "oidc"
    await ops.set_group_sso_rules("acme", "finans", link, value_rules("groups", ("Finans", "abc-1")))
    await ops.set_group_sso_rules("acme", "ik", link, value_rules("groups", ("HR",)))
    mappers = [m for m in kc.idp_mappers.values() if m["name"] != "email"]
    assert {m["identityProviderMapper"] for m in mappers} == {"oidc-advanced-group-idp-mapper"}
    finans = sorted((m for m in mappers if m["config"]["group"] == "/finans"), key=lambda m: m["name"])
    assert [json.loads(m["config"]["claims"]) for m in finans] == [[{"key": "groups", "value": "Finans"}],
                                                                  [{"key": "groups", "value": "abc-1"}]]
    assert finans[0]["config"]["are.claim.values.regex"] == "false" and finans[0]["config"]["syncMode"] == "INHERIT"
    assert await ops.group_sso_rules("acme", "finans") == value_rules("groups", ("Finans", "abc-1"))
    await ops.set_group_sso_rules("acme", "finans", link, ())
    assert await ops.group_sso_rules("acme", "finans") == ()
    assert await ops.group_sso_rules("acme", "ik") == value_rules("groups", ("HR",))
    assert "e" in kc.idp_mappers


async def test_sso_attribute_rule_is_one_advanced_mapper_with_regex_for_wildcards(ops, kc):
    """YT3 K5: kural başına bir eşleyici, koşullar aynı eşleyicide (VE); jokerli kuralda değerler düzenli ifade."""
    from modules.platform.domain.sso_groups import SsoCondition
    kc.idp = {"alias": "sso-acme", "providerId": "oidc", "config": {"hisar.groupClaim": "groups"}}
    link = await ops.sso_link("acme")
    rule = (SsoCondition("department", "Satış"), SsoCondition("office", "İstanbul*"))
    await ops.set_group_sso_rules("acme", "satis/mudurler", link, (rule,))
    (m,) = kc.idp_mappers.values()
    assert m["config"]["group"] == "/satis/mudurler" and m["config"]["are.claim.values.regex"] == "true"
    assert json.loads(m["config"]["claims"]) == [{"key": "department", "value": "Satış"},
                                                 {"key": "office", "value": "İstanbul.*"}]
    assert await ops.group_sso_rules("acme", "satis/mudurler") == (rule,)
