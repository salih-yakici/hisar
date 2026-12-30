"""KAY (ADR-112) HTTP sözleşmesi: kurumun koşu ayrıntısı ayarı /settings/run-detail — varsayılan kapalı, yalnızca
`analytics.run_detail.settings` izinli kişi okur ve değiştirir; kurulum anahtarı kapalıyken açılamaz; değişiklik
"kurum:" izli `limit.changed` olarak denetimde; başka kuruma geçmez. Sohbet notu için `/tenants/me` `run_detail`."""
from dataclasses import replace

import pytest

from apps.portal_api import dependencies as deps
from hisar_core.identity import Role
from hisar_core.permissions import Perm, permissions_for_role
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_assistants_api import _setup

URL = "/settings/run-detail"
OFF = {"allowed": False, "retention_days": 30, "retention_min": 7, "retention_max": 90}
ON = {"allowed": True, "retention_days": 60}


@pytest.fixture
def installed(monkeypatch):
    monkeypatch.setattr(deps.get_portal_settings(), "run_detail_enabled", True)       # RUN_DETAIL_ENABLED=true


async def _owner(client, idp, world, slug="acme"):
    t = await _setup(client, idp, world, slug)
    world.add_user(t, f"u-sahip-{slug}", role=Role.OWNER)
    await sign_in(client, idp, claims(f"u-sahip-{slug}"))
    return t


def _changes(world):
    return [(tid, k, d["old"], d["new"], d["by"], d["reason"]) for tid, a, k, d in world.audit
            if a == "limit.changed" and k.startswith("run_detail")]


async def test_owner_opens_changes_days_and_closes(client, idp, world, installed):
    t = await _owner(client, idp, world)
    assert (await client.get(URL)).json() == OFF
    assert (await client.get("/tenants/me")).json()["run_detail"] is False
    r = await client.put(URL, json={**ON, "reason": "KVKK metni yayında"}, headers=CSRF)
    assert (r.status_code, r.json()) == (200, {**OFF, **ON})
    assert (await client.get("/tenants/me")).json()["run_detail"] is True
    assert (await client.put(URL, json=ON, headers=CSRF)).status_code == 200                # değişmeyen yazılmaz
    r = await client.put(URL, json={"allowed": False, "retention_days": 60}, headers=CSRF)
    assert r.json() == {**OFF, "retention_days": 60}
    by, why = "kurum:u-sahip-acme", "KVKK metni yayında"
    assert _changes(world) == [(t.id, "run_detail_allowed", 0, 1, by, why),
                               (t.id, "run_detail_retention_days", 30, 60, by, why),
                               (t.id, "run_detail_allowed", 1, 0, by, "kurum ayarı")]
    for call in (client.delete, client.post, client.patch):
        assert (await call(URL, headers=CSRF)).status_code == 405


async def test_cannot_open_when_the_installation_is_off(client, idp, world, monkeypatch):
    await _owner(client, idp, world)
    r = await client.put(URL, json=ON, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "run_detail_disabled")
    assert (await client.get(URL)).json() == OFF and _changes(world) == []                  # süre de yazılmadı
    assert (await client.get("/auth/me")).json()["features"]["run_detail"] is False
    monkeypatch.setattr(deps.get_portal_settings(), "run_detail_enabled", True)
    assert (await client.put(URL, json=ON, headers=CSRF)).status_code == 200
    assert (await client.get("/auth/me")).json()["features"]["run_detail"] is True
    monkeypatch.setattr(deps.get_portal_settings(), "run_detail_enabled", False)            # anahtar sonradan kapandı
    assert (await client.get("/tenants/me")).json()["run_detail"] is False                  # sohbet notu da çıkmaz
    r = await client.put(URL, json={"allowed": False, "retention_days": 7}, headers=CSRF)
    assert r.json() == {**OFF, "retention_days": 7}


async def test_only_the_settings_permission_opens_it(client, idp, world, installed):
    """Yönetici ve üye 403; içerik izni (`view`) ayarı açmaz, yalnız ayar izni taşıyan üye değiştirir."""
    t = await _setup(client, idp, world)                                                    # u-acme: admin
    for extra, status in ((None, 403), (set(), 403), ({Perm.RUN_DETAIL_VIEW.value}, 403),
                          ({Perm.RUN_DETAIL_SETTINGS.value}, 200)):
        if extra is not None:
            user = world.add_user(t, "u-kisi", role=Role.MEMBER)
            world.users[t.id]["u-kisi"] = replace(user, permissions=permissions_for_role("member") | extra)
            await sign_in(client, idp, claims("u-kisi"))
        assert (await client.get(URL)).status_code == status, extra
        assert (await client.put(URL, json=ON, headers=CSRF)).status_code == status, extra
    assert len(_changes(world)) == 2
    assert (await client.get("/usage/runs")).status_code == 403                             # ayar izni okumayı kapsamaz


async def test_invalid_input_422(client, idp, world, installed):
    await _owner(client, idp, world)
    for body in ({}, {"allowed": True}, {"allowed": "belki", "retention_days": 30}, {**ON, "retention_days": 6},
                 {**ON, "retention_days": 91}, {**ON, "tenant_id": "x"}, {**ON, "reason": "g" * 301}):
        r = await client.put(URL, json=body, headers=CSRF)
        assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error"), body
    assert _changes(world) == []


async def test_setting_stays_in_its_tenant(client, idp, world, installed):
    await _owner(client, idp, world)
    await client.put(URL, json=ON, headers=CSRF)
    await _owner(client, idp, world, "globex")
    assert (await client.get(URL)).json() == OFF
    assert (await client.get("/tenants/me")).json()["run_detail"] is False
