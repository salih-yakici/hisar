"""YT2 uçtan uca (§5.8): kurum rolü → gruba → kişi gruba → yeni girişte izin belirteçte → gruptan çıkar → yeni
girişte yok; yetki yükseltme reddi (K4). Gerçek Keycloak (kurum realm'i, `hisar-realm-admin`), çalışan portal-api
(Traefik), sahip ve yönetici oturumuyla API üzerinden; temizlik `provisioned_tenant` (realm silinir: rol ve grup da).
"""
import secrets
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
import pytest

from hisar_core.permissions import Perm, permissions_for_role

from .conftest import PASSWORD
from .keycloak_helpers import browser_login, portal_client, realm_subject, set_password

pytestmark = pytest.mark.live
CSRF = {"X-Hisar-CSRF": "1"}
GRANTED = Perm.ANALYTICS_VIEW.value          # üyede yok, sahipte var: rolün gruptan geldiği tek kaynak
OWNER_ONLY = Perm.SSO_MANAGE.value           # yöneticide yok: yükseltme reddi


@asynccontextmanager
async def _sign_in(email: str) -> AsyncIterator[httpx.AsyncClient]:
    """Yeni giriş (yeni belirteç): izinler belirteçten oturuma (YT1, SG F2). İstemci bağlamda bir kez açılır."""
    async with portal_client() as client:
        r = await client.get("/auth/login", params={"email": email})
        r = await client.get("/auth/callback", params=await browser_login(r.headers["location"], email, PASSWORD))
        assert r.status_code == 302, r.text
        yield client


async def _invite(owner: httpx.AsyncClient, slug: str, role: str) -> tuple[str, str]:
    """Davet + parola (kurulum e-postasının yerine); (kullanıcı kimliği, e-posta)."""
    email = f"{role}-{secrets.token_hex(3)}@canli.test"
    r = await owner.post("/users", json={"email": email, "role": role}, headers=CSRF)
    assert r.status_code == 201, r.text
    await set_password(slug, await realm_subject(slug, email), email, PASSWORD)
    return r.json()["id"], email


async def _permissions(email: str) -> set[str]:
    async with _sign_in(email) as client:
        return set((await client.get("/auth/me")).json()["permissions"])


async def test_role_through_group_reaches_token_and_leaves_with_membership(provisioned_tenant):
    t = provisioned_tenant
    assert GRANTED not in permissions_for_role("member") and OWNER_ONLY not in permissions_for_role("admin")
    async with _sign_in(t["email"]) as owner:
        member_id, member_email = await _invite(owner, t["slug"], "member")
        assert GRANTED not in await _permissions(member_email)

        r = await owner.post("/settings/roles", json={"key": "analiz", "display_name": "Analiz",
                                                      "permissions": [GRANTED]}, headers=CSRF)
        assert r.status_code == 201, r.text
        assert (await owner.post("/settings/groups", json={"name": "canli-ekip"}, headers=CSRF)).status_code == 201
        r = await owner.put("/settings/groups/canli-ekip/roles", json={"roles": ["analiz"]}, headers=CSRF)
        assert r.status_code == 200 and r.json()["roles"] == ["analiz"], r.text
        r = await owner.put(f"/settings/groups/canli-ekip/members/{member_id}", headers=CSRF)
        assert r.status_code == 200 and "canli-ekip" in r.json()["groups"], r.text

        # yeni girişte belirteçte; "neden yetkili" grubu gösterir
        assert GRANTED in await _permissions(member_email)
        access = (await owner.get(f"/users/{member_id}/access")).json()
        sources = next(p["sources"] for p in access["permissions"] if p["name"] == GRANTED)
        assert {"role": "rol:k-analiz", "group": "canli-ekip"} in [{k: s[k] for k in ("role", "group")}
                                                                   for s in sources]

        r = await owner.delete(f"/settings/groups/canli-ekip/members/{member_id}", headers=CSRF)
        assert r.status_code == 200 and "canli-ekip" not in r.json()["groups"], r.text
        assert GRANTED not in await _permissions(member_email)


async def test_admin_cannot_escalate_through_roles_or_groups(provisioned_tenant):
    """K4: yönetici rol tanımlayamaz (sahibin işi) ve sahibin iznini taşıyan rolü gruba veremez."""
    t = provisioned_tenant
    async with _sign_in(t["email"]) as owner:
        _, admin_email = await _invite(owner, t["slug"], "admin")
        r = await owner.post("/settings/roles", json={"key": "sso-yonetimi", "display_name": "SSO yönetimi",
                                                      "permissions": [OWNER_ONLY]}, headers=CSRF)
        assert r.status_code == 201, r.text
        assert (await owner.post("/settings/groups", json={"name": "canli-sso"}, headers=CSRF)).status_code == 201
    async with _sign_in(admin_email) as admin:
        r = await admin.post("/settings/roles", json={"key": "kacak", "display_name": "Kaçak",
                                                      "permissions": [OWNER_ONLY]}, headers=CSRF)
        assert r.status_code == 403, r.text
        r = await admin.put("/settings/groups/canli-sso/roles", json={"roles": ["sso-yonetimi"]}, headers=CSRF)
        assert (r.status_code, r.json()["error"]["code"]) == (403, "permission_not_held"), r.text
        assert OWNER_ONLY not in set((await admin.get("/auth/me")).json()["permissions"])
