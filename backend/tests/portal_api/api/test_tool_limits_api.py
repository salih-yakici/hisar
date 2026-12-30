"""DYS (ADR-076 eki) HTTP sözleşmesi: kurumun araç sınırları /tenants/me/tool-limits. Okuma `studio.assistants.manage`,
yazma ve varsayılana dönüş `harness.tasks.limits`; kurum aralığı; aynı aracın sınırı toplamı geçemez; reddedilen istek
değer ve `limit.changed` bırakmaz; kurumlar ayrıdır. Varsayılan değerler limits.toml'dan okunur, burada yazılmaz."""
from dataclasses import replace

import pytest

from hisar_core.config import INFRA_DIR
from hisar_core.identity import Role
from hisar_core.limits import Limit, load_defaults
from hisar_core.permissions import Perm
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_assistants_api import _setup

URL = "/tenants/me/tool-limits"
TOTAL, EACH = Limit.AGENT_TOOL_CALLS_PER_RUN, Limit.AGENT_CALLS_PER_TOOL
DEFAULTS = load_defaults(INFRA_DIR / "limits.toml")


async def _owner(client, idp, world, slug="acme"):
    t = await _setup(client, idp, world, slug)
    world.add_user(t, f"u-sahip-{slug}", role=Role.OWNER)
    await sign_in(client, idp, claims(f"u-sahip-{slug}"))
    return t


async def _operator(world, t, limit, value):
    async with world(t.id) as uow:
        await uow.limits.change(t.id, limit, value, "operator:ops@host", "pilot")


async def _put(client, key, value):
    r = await client.put(f"{URL}/{key}", json={"value": value}, headers=CSRF)
    return r.status_code, r.json()["error"]["code"] if r.content else None


async def _reset(client, key):
    r = await client.post(f"{URL}/{key}/reset", json={}, headers=CSRF)
    return r.status_code, r.json()["error"]["code"] if r.content else None


async def _state(world, t):
    """(kurumun değerleri, kısıt değişikliği kayıtları)"""
    async with world(t.id) as uow:
        overrides = await uow.limits.overrides(t.id)
    return overrides, [(k, d) for tid, action, k, d in world.audit if tid == t.id and action == "limit.changed"]


OK, REFUSED = (204, None), (403, "forbidden")


@pytest.mark.parametrize(("role", "permissions", "reads", "writes"), [
    (Role.MEMBER, None, False, False),
    (Role.MEMBER, {Perm.ASSISTANTS_MANAGE.value}, True, False),
    (Role.MEMBER, {Perm.TASK_LIMITS.value}, False, True),
    (Role.ADMIN, None, True, False),
    (Role.OWNER, None, True, True),
])
async def test_reading_and_writing_ask_for_their_own_permission(client, idp, world, role, permissions, reads, writes):
    t = await _setup(client, idp, world)
    user = world.add_user(t, "u-kisi", role=role)
    if permissions is not None:
        world.users[t.id]["u-kisi"] = replace(user, permissions=frozenset(permissions))
    await sign_in(client, idp, claims("u-kisi"))
    r = await client.get(URL)
    assert r.status_code == (200 if reads else 403)
    if reads:
        assert [row["editable"] for row in r.json()] == [writes, writes]
    before = await _state(world, t)
    assert await _put(client, TOTAL, 50) == (OK if writes else REFUSED)
    assert await _reset(client, TOTAL) == (OK if writes else REFUSED)
    if not writes:
        assert await _state(world, t) == before


async def test_rows_carry_the_tenant_range_and_who_set_the_value(client, idp, world):
    t = await _owner(client, idp, world)
    base = {"editable": True, "set_by": None}
    total = {"key": TOTAL.value, "value": DEFAULTS[TOTAL], "default": DEFAULTS[TOTAL], "min": 5, "max": 100, **base}
    each = {"key": EACH.value, "value": DEFAULTS[EACH], "default": DEFAULTS[EACH], "min": 2, "max": 50, **base}
    assert (await client.get(URL)).json() == [total, each]
    await _operator(world, t, TOTAL, 0)                                       # operatör: sınırsız
    assert await _put(client, EACH, 3) == OK
    assert (await client.get(URL)).json() == [total | {"value": 0, "set_by": "operator"},
                                              each | {"value": 3, "set_by": "tenant"}]
    key, entry = (await _state(world, t))[1][-1]
    assert (key, entry["new"], entry["by"], entry["reason"]) == (EACH.value, 3, "kurum:u-sahip-acme", "kurum ayarı")


@pytest.mark.parametrize(("key", "other", "refused", "accepted"), [
    (TOTAL, EACH, (0, 4, 101), (5, 100)), (EACH, TOTAL, (0, 1, 51), (2, 50))])
async def test_range_edges(client, idp, world, key, other, refused, accepted):
    t = await _owner(client, idp, world)
    await _operator(world, t, other, 0)                                       # sıra kuralı araya girmesin
    before = await _state(world, t)
    for value in refused:
        assert await _put(client, key, value) == (400, "limit_invalid_value")
    assert await _state(world, t) == before
    for value in accepted:
        assert await _put(client, key, value) == OK
        assert (await _state(world, t))[0][key] == value


async def test_order_rule_on_write_and_reset(client, idp, world):
    t = await _owner(client, idp, world)
    total = DEFAULTS[TOTAL]
    assert await _put(client, TOTAL, total + 5) == OK
    assert await _put(client, EACH, total + 5) == OK                          # eşit olabilir
    before = await _state(world, t)
    assert await _put(client, EACH, total + 6) == (400, "limit_invalid_value")
    assert await _put(client, TOTAL, total + 4) == (400, "limit_invalid_value")
    assert await _reset(client, TOTAL) == (400, "limit_invalid_value")
    assert await _state(world, t) == before
    assert await _reset(client, EACH) == OK                                   # önce aynı aracınki
    assert await _reset(client, TOTAL) == OK
    assert (await _state(world, t))[0] == {}


@pytest.mark.parametrize(("unlimited", "key", "value"), [(TOTAL, EACH, 50), (EACH, TOTAL, 5)])
async def test_no_order_rule_when_one_is_unlimited(client, idp, world, unlimited, key, value):
    t = await _owner(client, idp, world)
    await _operator(world, t, unlimited, 0)
    assert await _put(client, key, value) == OK
    assert await _reset(client, key) == OK


async def test_operator_value_and_other_keys(client, idp, world):
    t = await _owner(client, idp, world)
    await _operator(world, t, EACH, 4)
    before = await _state(world, t)
    assert await _reset(client, EACH) == REFUSED                              # operatörünkini operatör kaldırır
    for call in (_put(client, "agent_max_turns", 9), _reset(client, "agent_max_turns"),
                 _put(client, "task_full_min_days", 7)):
        assert await call == REFUSED
    assert await _put(client, "yok", 9) == (404, "not_found")
    assert await _reset(client, "yok") == (404, "not_found")
    for path in ("/tasks/limits", "/usage/limits"):                           # bu anahtarların tek kapısı araç sınırları
        for key in (TOTAL, EACH):
            assert (await client.put(f"{path}/{key}", json={"value": 5}, headers=CSRF)).status_code == 403
            assert (await client.post(f"{path}/{key}/reset", json={}, headers=CSRF)).status_code == 403
    assert await _state(world, t) == before
    assert await _put(client, EACH, 3) == OK                                  # son yazan geçerli


async def test_one_tenant_does_not_touch_another(client, idp, world):
    globex = await _owner(client, idp, world, "globex")
    assert await _put(client, TOTAL, 60) == OK
    before = await _state(world, globex)
    acme = await _owner(client, idp, world, "acme")
    assert (await client.get(URL)).json()[0]["set_by"] is None
    assert await _put(client, TOTAL, 70) == OK
    assert await _reset(client, TOTAL) == OK
    assert await _state(world, globex) == before
    assert [d["new"] for _, d in (await _state(world, acme))[1]] == [70, DEFAULTS[TOTAL]]
