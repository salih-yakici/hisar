"""OT O4 (ADR-076) HTTP sözleşmesi: kademe 4 — kurum ayarı (yalnızca owner; kapatınca 4 → 3), kapı (kademe 3 geçmişi
pilot eşikleriyle, kurum ve platform izni, onaylı yazma listesinin her aracı için soru), dört göz (onaylayan owner),
kurumdan tek tıkla durdurma, tetikte kapı tutmazsa bir alt kademe."""
import uuid
from dataclasses import replace
from datetime import UTC, datetime, timedelta

from hisar_core.identity import Role
from modules.harness.services.tasks import TaskFire

from ..fakes import claims
from .conftest import CSRF, sign_in
from .test_task_autonomy_api import _eval, _gate, _setup
from .test_tasks_api import _Keys, _Runs, scheduler  # noqa: F401 (fikstür)


def _level(world, task, level):
    tid = uuid.UUID(task["id"])
    tenant, record = world.agent_tasks[tid]
    world.agent_tasks[tid] = (tenant, replace(record, level=level))


async def _ready(client, idp, world, mcp_gw, resolver):
    """Kademe 3'teki görev, ölçüm geçer, kurumda ikinci owner var ve tam otonomi açık."""
    t, assistant, task = await _setup(client, idp, world, mcp_gw, resolver)
    _eval(world, t, assistant)
    _level(world, task, 3)
    world.add_user(t, "u-sahip", role=Role.OWNER)
    await sign_in(client, idp, claims("u-sahip", "acme"))
    r = await client.put("/tasks/settings", json={"full_autonomy": True}, headers=CSRF)
    assert r.status_code == 200 and r.json()["full_autonomy"] is True
    await sign_in(client, idp, claims("u-acme", "acme"))
    return t, assistant, task


async def test_settings_owner_only(client, idp, world, mcp_gw, resolver, scheduler):  # noqa: F811
    await _setup(client, idp, world, mcp_gw, resolver)
    assert (await client.get("/tasks/settings")).json() == {"full_autonomy": False, "platform_allows": True,
                                                            "lowered": 0}
    assert (await client.put("/tasks/settings", json={"full_autonomy": True}, headers=CSRF)).status_code == 403


async def test_full_gate_history_org_and_pilot_thresholds(client, idp, world, mcp_gw, resolver, scheduler):  # noqa: F811
    t, assistant, task = await _ready(client, idp, world, mcp_gw, resolver)
    gate = await _gate(client, task)
    assert gate["target_level"] == 4 and gate["passed"], gate
    tid = uuid.UUID(task["id"])
    world.autonomy_history = {tid: (datetime.now(UTC) - timedelta(days=5), 0, 3, 1)}       # kısa, az, hatalı
    history = next(c for c in (await _gate(client, task))["checks"] if c["key"] == "history")
    assert not history["ok"] and "5 gündür" in history["detail"] and "3 onaysız yazma" in history["detail"]
    world.task_full_min_days, world.task_full_min_auto_writes = 0, 0                    # pilot: kurum gevşetir
    history = next(c for c in (await _gate(client, task))["checks"] if c["key"] == "history")
    assert not history["ok"] and "hata %33" in history["detail"]                        # hata hâlâ tutmuyor
    world.autonomy_history = {}
    world.task_full_autonomy_allowed = 0                                                # platform kapattı
    org = next(c for c in (await _gate(client, task))["checks"] if c["key"] == "org")
    assert not org["ok"] and "platformca" in org["detail"]


async def test_request_needs_owner_approval(client, idp, world, mcp_gw, resolver, scheduler):  # noqa: F811
    t, assistant, task = await _ready(client, idp, world, mcp_gw, resolver)
    world.add_user(t, "u-yonetici", role=Role.ADMIN)
    r = await client.post(f"/tasks/{task['id']}/autonomy", json={"level": 4}, headers=CSRF)
    assert r.status_code == 202, r.text
    cr = r.json()["change_request"]["id"]
    await sign_in(client, idp, claims("u-yonetici", "acme"))
    assert (await client.post(f"/change-requests/{cr}/approve", headers=CSRF)).status_code == 403    # admin değil
    await sign_in(client, idp, claims("u-sahip", "acme"))
    r = await client.post(f"/change-requests/{cr}/approve", headers=CSRF)
    assert r.status_code == 200 and r.json()["status"] == "approved"
    assert (await client.get(f"/tasks/{task['id']}")).json()["level"] == 4


async def test_owner_turning_off_and_stop_lower_to_three(client, idp, world, mcp_gw, resolver, scheduler):  # noqa: F811
    t, assistant, task = await _ready(client, idp, world, mcp_gw, resolver)
    _level(world, task, 4)
    assert (await client.post("/tasks/full-autonomy/stop", headers=CSRF)).json() == {"count": 1}
    assert (await client.get(f"/tasks/{task['id']}")).json()["level"] == 3
    _level(world, task, 4)
    await sign_in(client, idp, claims("u-sahip", "acme"))
    r = await client.put("/tasks/settings", json={"full_autonomy": False}, headers=CSRF)
    assert r.json()["lowered"] == 1 and (await client.get(f"/tasks/{task['id']}")).json()["level"] == 3


async def test_fire_lowers_one_level_when_full_gate_fails(client, idp, world, mcp_gw, resolver, scheduler):  # noqa: F811
    t, assistant, task = await _ready(client, idp, world, mcp_gw, resolver)
    _level(world, task, 4)
    world.full_autonomy = {}                                                              # kurum izni kalktı
    keys = _Keys()
    assert await TaskFire(world, scheduler, keys, _Runs()).fire(t.id, uuid.UUID(task["id"])) == "started"
    got = (await client.get(f"/tasks/{task['id']}")).json()
    assert keys.levels == [3] and got["level"] == 3 and got["lowered_reason"].startswith("Kurum izni kapalı")


async def test_memory_list_and_forget(client, idp, world, mcp_gw, resolver, scheduler):  # noqa: F811
    t, assistant, task = await _setup(client, idp, world, mcp_gw, resolver)
    tid = uuid.UUID(task["id"])
    world.task_memory = {tid: [("SCRUM-1", "kapatıldı", datetime.now(UTC))]}
    assert [m["key"] for m in (await client.get(f"/tasks/{tid}/memory")).json()] == ["SCRUM-1"]
    assert (await client.delete(f"/tasks/{tid}/memory/SCRUM-1", headers=CSRF)).status_code == 204
    assert (await client.get(f"/tasks/{tid}/memory")).json() == []
    assert (await client.delete(f"/tasks/{tid}/memory/yok", headers=CSRF)).status_code == 404


async def test_weekly_digest_numbers_only_and_summary(client, idp, world, mcp_gw, resolver, scheduler,  # noqa: F811
                                                      notifier):
    """Haftalık özet (OT O4): sahibine yalnızca sayılar; işi olmayan sahibe gitmez; portal özeti rolüne göre."""
    from modules.harness.services.task_digest import TaskDigest

    from ..fakes import deliver_notices
    t, _, _ = await _setup(client, idp, world, mcp_gw, resolver)
    world.add_user(t, "u-uye", role=Role.MEMBER)
    world.task_weekly = {t.id: [("u-acme", 12, 1, 0), ("u-uye", 0, 0, 0)]}
    assert await TaskDigest(world, world).run() == 1
    assert all(await deliver_notices(world, notifier))
    assert notifier.digests == [("u-acme@test", 12, 1, 0)]
    assert (await client.get("/tasks/weekly")).json() == {"auto_writes": 12, "failed": 1, "lowered": 0}
    await sign_in(client, idp, claims("u-uye", "acme"))
    assert (await client.get("/tasks/weekly")).json() == {"auto_writes": 0, "failed": 0, "lowered": 0}
