"""HTTP sözleşmesi: kurumun saat dilimi (DZ3 A5, docs/03 › Kurum). `PUT /tenants/me/timezone` yalnızca
`platform.settings.manage` (varsayılan owner / admin); IANA adı; boş → kurulum varsayılanı; değişince denetim kaydı
ve olay (görevlerin cron kayıtları yeni dilimle yeniden kurulur); başka kurumun ayarı değişmez."""
import uuid

from hisar_core.config import get_settings
from hisar_core.identity import Role
from modules.harness.contract import ON_TENANT_TIMEZONE_CHANGED
from modules.harness.services.tasks import TaskFire
from tests.contracts.harness.fakes import FakeTaskScheduler
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_assistants_api import _create, _setup
from .test_tasks_api import _body, _Keys, _Runs


async def test_owner_sets_and_resets_timezone(client, idp, world):
    t = await _setup(client, idp, world)
    default = get_settings().default_timezone
    assert (await client.get("/tenants/me")).json()["timezone"] == default
    r = await client.put("/tenants/me/timezone", json={"timezone": " Europe/Berlin "}, headers=CSRF)
    assert (r.status_code, r.json()) == (200, {"timezone": "Europe/Berlin"})
    assert (await client.get("/tenants/me")).json()["timezone"] == "Europe/Berlin"
    changed = [d for tid, a, _, d in world.audit if tid == t.id and a == "tenant.timezone_changed"]
    assert changed == [{"by": "u-acme", "from": default, "to": "Europe/Berlin"}]
    jobs = [j for j in world.jobs if j.workflow == ON_TENANT_TIMEZONE_CHANGED]
    assert [j.args for j in jobs] == [(str(t.id),)]                     # olay yalnızca kimlik taşır
    again = await client.put("/tenants/me/timezone", json={"timezone": "Europe/Berlin"}, headers=CSRF)
    assert again.status_code == 200 and len([j for j in world.jobs if j.workflow == ON_TENANT_TIMEZONE_CHANGED]) == 1
    reset = await client.put("/tenants/me/timezone", json={"timezone": None}, headers=CSRF)
    assert reset.json() == {"timezone": default}


async def test_invalid_name_and_member_are_rejected(client, idp, world):
    t = await _setup(client, idp, world)
    for bad in ("Mars/Olympus", "europe/istanbul", "UTC+3", "x" * 65):
        r = await client.put("/tenants/me/timezone", json={"timezone": bad}, headers=CSRF)
        assert r.status_code == 422, bad
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    r = await client.put("/tenants/me/timezone", json={"timezone": "Asia/Tokyo"}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (403, "forbidden")
    assert (await client.get("/tenants/me")).json()["timezone"] == get_settings().default_timezone   # üye okur


async def test_other_tenant_is_not_affected(client, idp, world):
    await _setup(client, idp, world)
    await client.put("/tenants/me/timezone", json={"timezone": "Asia/Tokyo"}, headers=CSRF)
    await _setup(client, idp, world, "rakip")
    assert (await client.get("/tenants/me")).json()["timezone"] == get_settings().default_timezone


async def test_change_reschedules_tasks_in_the_new_zone(client, idp, world):
    """Olay tüketicisi (harness, `TaskFire.reschedule`): bütün görevlerin cron'u yeni dilimle; durdurulmuş görev
    durdurulmuş kalır. Yeni görev de kurumun dilimiyle kurulur."""
    from apps.portal_api import dependencies as deps
    scheduler = FakeTaskScheduler()
    client._transport.app.dependency_overrides[deps.get_task_scheduler] = lambda: scheduler  # type: ignore[attr-defined]
    t = await _setup(client, idp, world)
    assistant = await _create(client, [])
    first = (await client.post("/tasks", json=_body(assistant["id"]), headers=CSRF)).json()
    second = (await client.post("/tasks", json=_body(assistant["id"], name="Akşam"), headers=CSRF)).json()
    await client.post(f"/tasks/{second['id']}/pause", headers=CSRF)
    default = get_settings().default_timezone
    assert {s["timezone"] for s in scheduler.schedules.values()} == {default}
    await client.put("/tenants/me/timezone", json={"timezone": "America/New_York"}, headers=CSRF)
    assert await TaskFire(world, scheduler, _Keys(), _Runs()).reschedule(t.id) == 2
    one, two = scheduler.schedules[uuid.UUID(first["id"])], scheduler.schedules[uuid.UUID(second["id"])]
    assert (one["timezone"], one["status"]) == ("America/New_York", "ACTIVE")
    assert (two["timezone"], two["status"]) == ("America/New_York", "PAUSED")
    third = (await client.post("/tasks", json=_body(assistant["id"], name="Öğle"), headers=CSRF)).json()
    assert scheduler.schedules[uuid.UUID(third["id"])]["timezone"] == "America/New_York"
