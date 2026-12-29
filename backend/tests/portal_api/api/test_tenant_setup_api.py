"""HTTP sözleşmesi: kurumun ilk kurulumu ve logosu (IKK). Kurulum durumu yalnız `GET /tenants/me`'de; ad, simge ve
logo sürümü üyeye görünür, talimat görünmez. Logo `private, no-cache` ve ETag ile."""
import pytest

from hisar_core.identity import Role
from tests.contracts.platform.fakes import claims
from tests.contracts.platform.test_tenant_logo import picture
from tests.modules.harness.test_image_input import BusyCleaner

from .conftest import CSRF, sign_in
from .test_chat_api import _setup

SETTINGS, SETUP = "/tenants/me/general-assistant", "/tenants/me/general-assistant/setup"
LOGO, IMAGE = "/tenants/me/logo", "/tenants/me/logo.webp"
IDENTITY = ("setup_state", "general_assistant_name", "general_assistant_avatar", "logo")


async def _me(client) -> tuple:
    body = (await client.get("/tenants/me")).json()
    assert "instructions" not in body
    return tuple(body[k] for k in IDENTITY)


def _put_logo(client, data: bytes):
    return client.put(LOGO, files={"file": ("gizli-ad.png", data)}, headers=CSRF)


async def test_setup_then_409_and_member_view(client, idp, world):
    t = await _setup(client, idp, world)
    assert await _me(client) == ("pending", None, None, None)
    r = await client.post(SETUP, json={"name": "Ada", "instructions": "Gizli kimlik", "avatar": "preset:orbit-teal"},
                          headers=CSRF)
    assert r.status_code == 200, r.text
    assert (r.json()["name"], r.json()["avatar"], r.json()["instructions"]) == ("Ada", "preset:orbit-teal", "Gizli kimlik")
    assert "setup_state" not in r.json() and "setup_state" not in (await client.get(SETTINGS)).json()
    again = await client.post(SETUP, json={"name": "Bora", "instructions": "x"}, headers=CSRF)
    assert (again.status_code, again.json()["error"]["code"]) == (409, "general_setup_done")
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    assert await _me(client) == ("done", "Ada", "preset:orbit-teal", None)
    denied = await client.post(SETUP, json={"name": "Bora", "instructions": "x"}, headers=CSRF)
    assert (denied.status_code, denied.json()["error"]["code"]) == (403, "forbidden")


@pytest.mark.parametrize("body", [{"name": "Ada"}, {"instructions": "x"}, {"name": "", "instructions": "x"},
                                  {"name": "Ada", "instructions": ""}, {"name": "Ada", "instructions": "  "},
                                  {"name": "a" * 41, "instructions": "x"}, {"name": "Ada", "instructions": "x" * 4001}])
async def test_setup_invalid_422(client, idp, world, body):
    await _setup(client, idp, world)
    r = await client.post(SETUP, json=body, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error")
    assert await _me(client) == ("pending", None, None, None)


async def test_put_without_instructions_keeps_text_and_empty_clears(client, idp, world):
    await _setup(client, idp, world)
    await client.put(SETTINGS, json={"enabled": True, "instructions": "Resmi yaz."}, headers=CSRF)
    r = await client.put(SETTINGS, json={"enabled": True, "name": "Ada", "avatar": "spark-navy"}, headers=CSRF)
    assert (r.json()["instructions"], r.json()["name"], r.json()["avatar"]) == ("Resmi yaz.", "Ada", "preset:spark-navy")
    r = await client.put(SETTINGS, json={"enabled": True, "instructions": ""}, headers=CSRF)
    assert (r.json()["instructions"], r.json()["name"]) == ("", "Ada")
    r = await client.put(SETTINGS, json={"enabled": True, "name": None, "avatar": None}, headers=CSRF)
    assert (r.json()["instructions"], r.json()["name"], r.json()["avatar"]) == ("", None, None)
    bad = await client.put(SETTINGS, json={"enabled": True, "avatar": "yok-yok"}, headers=CSRF)
    assert (bad.status_code, bad.json()["error"]["code"]) == (422, "avatar_invalid")


async def test_logo_upload_cache_member_and_delete(client, idp, world):
    t = await _setup(client, idp, world)
    assert (await client.get(IMAGE)).status_code == 404
    r = await _put_logo(client, picture())
    assert r.status_code == 200, r.text
    version = r.json()["logo"]
    assert (await _me(client))[3] == version and "gizli" not in str(world.audit)
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    img = await client.get(IMAGE)
    assert (img.status_code, img.headers["content-type"]) == (200, "image/webp")
    assert (img.headers["cache-control"], img.headers["x-content-type-options"]) == ("private, no-cache", "nosniff")
    same = await client.get(IMAGE, headers={"If-None-Match": img.headers["etag"]})
    assert (same.status_code, same.headers["cache-control"], same.content) == (304, "private, no-cache", b"")
    for call in (_put_logo(client, picture()), client.delete(LOGO, headers=CSRF)):
        r = await call
        assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden")
    globex = world.add_tenant("globex")
    world.add_user(globex, "u-globex", role=Role.ADMIN)
    await sign_in(client, idp, claims("u-globex"))
    assert (await client.get(IMAGE)).status_code == 404 and (await _me(client))[3] is None      # başka kurum görmez
    assert (await client.delete(LOGO, headers=CSRF)).status_code == 204
    assert t.id in world.logos


async def test_logo_rejects(client, idp, world):
    await _setup(client, idp, world)
    for data, expected in ((b"<svg/>", (422, "tenant_logo_invalid")), (b"x" * 2_200_000, (413, "payload_too_large"))):
        r = await _put_logo(client, data)
        assert (r.status_code, r.json()["error"]["code"]) == expected
    client._transport.app.state.image_cleaner = BusyCleaner(concurrency=1, timeout_s=1)
    r = await _put_logo(client, picture())
    assert (r.status_code, r.json()["error"]["code"]) == (429, "rate_limited")
