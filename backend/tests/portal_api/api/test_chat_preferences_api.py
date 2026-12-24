"""HTTP sözleşmesi: kişinin genel sohbet tercihi (GDS, ADR-026 eki): düşünme seviyesi kişi başına kalıcı, modelin
listesiyle denetlenir, aynı kayıttaki bellek alanlarını silmez; başka kişi ve başka kurum görmez, değiştiremez."""
from dataclasses import replace

import pytest

from apps.shared.wiring.catalog import get_model_catalog
from hisar_core.identity import Role
from hisar_core.permissions import Perm, permissions_for_role
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_assistants_api import _setup
from .test_general_settings_api import _reasoning_catalog

URL, MEMORY = "/chat-preferences", "/memory/settings"


async def _put(client, value):
    return await client.put(URL, json={"reasoning_effort": value}, headers=CSRF)


async def _get(client):
    r = await client.get(URL)
    assert r.status_code == 200, r.text
    return r.json()


async def test_choice_starts_empty_is_kept_and_cleared(client, idp, world):
    t = await _setup(client, idp, world)
    _reasoning_catalog(client)
    assert await _get(client) == {"reasoning_effort": None}
    for level in ("low", "none", None):                    # "none" açıkça Kapalı, null kurumun seçimi
        r = await _put(client, level)
        assert (r.status_code, r.json()) == (200, {"reasoning_effort": level}), r.text
        assert await _get(client) == {"reasoning_effort": level}
    entries = [d for tid, act, _, d in world.audit if tid == t.id and act == "chat.user_setting"]
    assert [d["reasoning_effort"] for d in entries] == ["low", "none", None]
    assert all(d.keys() == {"by", "reasoning_effort"} for d in entries)


async def test_unsupported_level_is_rejected_with_its_field_and_leaves_no_trace(client, idp, world):
    await _setup(client, idp, world)
    _reasoning_catalog(client)
    await _put(client, "low")
    r = await _put(client, "xhigh")                         # kümede var, modelin listesinde yok
    error = r.json()["error"]
    assert (r.status_code, error["code"]) == (422, "validation_error")
    assert error["details"] == [{"field": "reasoning_effort", "issue": "unsupported"}]
    r = await _put(client, "cok")                           # küme dışı
    assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error")
    assert await _get(client) == {"reasoning_effort": "low"}


async def test_model_without_the_saved_level_reads_as_the_tenants_choice(client, idp, world):
    await _setup(client, idp, world)
    _reasoning_catalog(client)
    await _put(client, "high")
    client._transport.app.dependency_overrides.pop(get_model_catalog)        # yerel model: düşünme yeteneği yok
    assert await _get(client) == {"reasoning_effort": None}
    assert (await _put(client, "high")).status_code == 422
    _reasoning_catalog(client)
    assert await _get(client) == {"reasoning_effort": "high"}                # saklı seçim silinmedi


async def test_memory_settings_and_chat_preference_keep_each_others_fields(client, idp, world):
    await _setup(client, idp, world)
    _reasoning_catalog(client)
    await client.put(MEMORY, json={"off": True, "general_chat": True}, headers=CSRF)
    await _put(client, "low")
    assert (await client.get(MEMORY)).json() == {"off": True, "general_chat": True}
    await client.put(MEMORY, json={"off": False, "general_chat": False}, headers=CSRF)
    assert await _get(client) == {"reasoning_effort": "low"}
    assert (await client.delete("/memory", headers=CSRF)).status_code == 204  # "tümünü sil" seçimi silmez
    assert await _get(client) == {"reasoning_effort": "low"}


async def test_choice_belongs_to_one_person_of_one_tenant(client, idp, world):
    t = await _setup(client, idp, world)
    _reasoning_catalog(client)
    await _put(client, "high")
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    assert await _get(client) == {"reasoning_effort": None}                  # aynı kurumun başka kişisi
    assert (await _put(client, "low")).status_code == 200                    # üye kendi seçimini yazar
    await _setup(client, idp, world, slug="globex")
    assert await _get(client) == {"reasoning_effort": None}                  # başka kurum


@pytest.mark.parametrize("method", ["GET", "PUT"])
async def test_without_chat_permission_is_forbidden(client, idp, world, method):
    t = await _setup(client, idp, world)
    world.add_user(t, "u-yazisiz", role=Role.MEMBER)
    u = world.users[t.id]["u-yazisiz"]
    world.users[t.id]["u-yazisiz"] = replace(u, permissions=permissions_for_role("member") - {Perm.CHAT_USE.value})
    await sign_in(client, idp, claims("u-yazisiz"))
    r = await client.request(method, URL, json={"reasoning_effort": None} if method == "PUT" else None, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden")


async def test_without_a_session_is_unauthorized(client):
    assert (await client.get(URL)).status_code == 401
