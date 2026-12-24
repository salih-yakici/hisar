"""Kurumun sohbette resim anahtarı HTTP sözleşmesi (GR adım 5, K4; security koşul 13): `PUT /tenants/me/image-input`.
Gerçek `ImageInputSettingsService` portalın kapsamıyla (sahte dünya); kısıt değeri ve denetim kaydı platform dünyasına
yazılır, okuma `GET /tenants/me` `limits.image_input_allowed`. Mutlu yol (`platform.settings.manage`), izinsiz üye 403
(değer ve kayıt değişmez), geçersiz girdi 422 (tip, eksik alan, gerekçe uzunluğu, kurum / rol alanı), iki kurum."""
from hisar_core.identity import Role
from hisar_core.limits import Limit
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_assistants_api import _setup

URL = "/tenants/me/image-input"
KEY = "image_input_allowed"


async def _shown(client) -> int:
    """Oturumdaki kurumun `GET /tenants/me` değeri (sahte platform birimi yalnızca kurumun koyduğu değeri ekler)."""
    return (await client.get("/tenants/me")).json()["limits"][KEY]


async def _value(world, tenant_id) -> int:
    """Kurumun etkin değeri (platform varsayılanı `infra/limits.toml` ?? kurum değeri)."""
    async with world(tenant_id) as uow:
        return await uow.limits.get(tenant_id, Limit.IMAGE_INPUT_ALLOWED)


def _changes(world, tenant_id) -> list[dict]:
    return [d for tid, a, k, d in world.audit if a == "limit.changed" and k == KEY and tid == tenant_id]


async def test_settings_manager_turns_off_and_on_and_tenants_me_reflects_it(client, idp, world):
    t = await _setup(client, idp, world)                                   # u-acme: admin (kurum ayarları)
    assert await _value(world, t.id) == 1                                  # önerilen varsayılan açık (K4)
    r = await client.put(URL, json={"allowed": False, "reason": "Pilot bitti"}, headers=CSRF)
    assert (r.status_code, r.json()) == (200, {"allowed": False})
    assert await _shown(client) == 0
    assert (await client.put(URL, json={"allowed": True}, headers=CSRF)).json() == {"allowed": True}
    assert await _shown(client) == 1
    assert _changes(world, t.id) == [{"old": 1, "new": 0, "by": "kurum:u-acme", "reason": "Pilot bitti"},
                                     {"old": 0, "new": 1, "by": "kurum:u-acme", "reason": "kurum ayarı"}]


async def test_member_without_permission_gets_403_and_value_stays(client, idp, world):
    t = await _setup(client, idp, world)
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    r = await client.put(URL, json={"allowed": False}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden")
    assert await _value(world, t.id) == 1                                  # değer değişmedi
    assert _changes(world, t.id) == []


async def test_invalid_input_422(client, idp, world):
    t = await _setup(client, idp, world)
    for body in ({"allowed": "belki"}, {}, {"allowed": False, "reason": "g" * 301},
                 {"allowed": False, "tenant_id": str(t.id)}, {"allowed": False, "role": "owner"}):
        r = await client.put(URL, json=body, headers=CSRF)
        assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error"), body
    assert _changes(world, t.id) == []
    r = await client.put(URL, json={"allowed": False, "reason": "g" * 300}, headers=CSRF)
    assert r.status_code == 200
    assert _changes(world, t.id)[-1]["reason"] == "g" * 300
    assert await _shown(client) == 0


async def test_one_tenants_change_does_not_touch_another(client, idp, world):
    acme = await _setup(client, idp, world)
    globex = await _setup(client, idp, world, slug="globex")
    assert (await client.put(URL, json={"allowed": False}, headers=CSRF)).status_code == 200   # globex kapatır
    assert await _shown(client) == 0
    assert (await _value(world, globex.id), await _value(world, acme.id)) == (0, 1)
    assert _changes(world, acme.id) == []
    assert [d["by"] for d in _changes(world, globex.id)] == ["kurum:u-globex"]
