"""WA (ADR-107) HTTP sözleşmesi: kurumun web araması ayarı /tenants/me/web-search — varsayılan kapalı; asistan gören
herkes okur (sihirbazdaki "kurum kapalı" notu), yalnızca `harness.tasks.limits` izinli kişi (owner) değiştirir;
değişiklik "kurum:" izli `limit.changed` olarak denetimde; aylık sınır operatörün, yalnızca görünür; kurum ayarı başka
kuruma geçmez; kurumun koyduğu değeri kurum varsayılana döndürebilir (`by_tenant`)."""
from hisar_core.identity import Actor, Principal, Role
from hisar_core.limits import Limit
from modules.harness.domain.task_limits import WEB_GROUPS, WEB_PLATFORM
from modules.harness.services.task_limits import TaskLimitsService
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_assistants_api import _setup

URL = "/tenants/me/web-search"


async def _owner(client, idp, world, slug="acme"):
    t = await _setup(client, idp, world, slug)
    world.add_user(t, f"u-sahip-{slug}", role=Role.OWNER)
    await sign_in(client, idp, claims(f"u-sahip-{slug}"))
    return t


async def test_default_off_read_by_members_changed_only_by_owner(client, idp, world):
    t = await _setup(client, idp, world)                              # u-acme: admin
    body = (await client.get(URL)).json()
    assert body == {"allowed": False, "editable": False, "set_by": None, "monthly_limit": 300}
    r = await client.put(URL, json={"allowed": True}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden")     # admin açamaz
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    assert (await client.get(URL)).json()["allowed"] is False                    # üye okur
    assert (await client.put(URL, json={"allowed": True}, headers=CSRF)).status_code == 403
    assert not [a for _, a, k, _ in world.audit if a == "limit.changed" and k == "web_search_allowed"]


async def test_owner_turns_on_and_off_and_each_change_is_audited(client, idp, world):
    t = await _owner(client, idp, world)
    r = await client.put(URL, json={"allowed": True, "reason": "KVKK bildirimi yapıldı"}, headers=CSRF)
    assert r.status_code == 200
    assert r.json() == {"allowed": True, "editable": True, "set_by": "tenant", "monthly_limit": 300}
    assert (await client.put(URL, json={"allowed": False}, headers=CSRF)).json()["allowed"] is False
    changes = [(tid, d) for tid, a, k, d in world.audit if a == "limit.changed" and k == "web_search_allowed"]
    assert [d["new"] for _, d in changes] == [1, 0] and {tid for tid, _ in changes} == {t.id}
    assert changes[0][1]["by"] == "kurum:u-sahip-acme" and changes[0][1]["reason"] == "KVKK bildirimi yapıldı"
    assert changes[1][1]["reason"] == "kurum ayarı"
    r = await client.put(URL, json={"allowed": "evet"}, headers=CSRF)
    assert r.status_code == 422


async def test_tenant_setting_stays_in_its_tenant_and_monthly_limit_is_operators(client, idp, world):
    acme = await _owner(client, idp, world)
    async with world(acme.id) as uow:                                  # operatörün aylık sınırı
        await uow.limits.change(acme.id, Limit.WEB_SEARCHES_PER_MONTH, 500, "operator:ops@host", "pilot")
    await client.put(URL, json={"allowed": True}, headers=CSRF)
    assert (await client.get(URL)).json()["monthly_limit"] == 500
    await _owner(client, idp, world, "globex")
    assert (await client.get(URL)).json() == {"allowed": False, "editable": True, "set_by": None, "monthly_limit": 300}


async def test_tenant_can_reset_its_own_value_through_the_shared_mechanism(client, idp, world):
    """Adım 1 notu: kurumun sıfırlaması `by_tenant` ile (operatör yolu 403)."""
    t = await _owner(client, idp, world)
    await client.put(URL, json={"allowed": True}, headers=CSRF)
    svc = TaskLimitsService(world, WEB_GROUPS, WEB_PLATFORM, count_autonomous=False)
    await svc.reset(Principal(t.id, Actor.USER, "u-sahip-acme", Role.OWNER), "web_search_allowed", None)
    assert (await client.get(URL)).json()["allowed"] is False
