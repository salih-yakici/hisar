"""OT O4 §10 HTTP sözleşmesi: kurumun görev ayarları — herkes okur, yalnızca owner değiştirir; platform aralığı
(`BOUNDS`) dışı reddedilir, iki kat kuralı yok; operatörün anahtarları kurumca değiştirilemez; varsayılana dönüş yalnızca
kurumun koyduğu değerde; geçmişte "kurum" işareti; kademe 3–4'teki görev sayısı (sıkılaşma uyarısı)."""
from hisar_core.identity import Role
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_assistants_api import _setup


def _row(body, key):
    return next(r for r in body["limits"] if r["key"] == key)


async def _owner(client, idp, world):
    t = await _setup(client, idp, world)
    world.add_user(t, "u-sahip", role=Role.OWNER)
    await sign_in(client, idp, claims("u-sahip"))
    return t


async def test_read_by_everyone_edit_by_owner(client, idp, world):
    t = await _setup(client, idp, world)                              # u-acme: admin
    body = (await client.get("/tasks/limits")).json()
    row = _row(body, "task_full_min_days")
    assert row == {"key": "task_full_min_days", "group": "level4", "value": 30, "default": 30, "min": 0, "max": 90,
                   "editable": False, "set_by": None}
    assert _row(body, "task_tpm")["group"] == "platform" and body["autonomous_tasks"] == 0
    r = await client.put("/tasks/limits/task_full_min_days", json={"value": 7}, headers=CSRF)
    assert r.status_code == 403                                       # admin değiştiremez
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    assert (await client.get("/tasks/limits")).status_code == 200     # üye okur


async def test_owner_changes_within_bounds_both_ways(client, idp, world):
    await _owner(client, idp, world)
    assert _row((await client.get("/tasks/limits")).json(), "task_full_min_days")["editable"] is True
    assert (await client.put("/tasks/limits/task_full_min_days", json={"value": 7}, headers=CSRF)).status_code == 204
    assert (await client.put("/tasks/limits/task_full_min_days", json={"value": 80},       # iki kat kuralı yok
                             headers=CSRF)).status_code == 204
    row = _row((await client.get("/tasks/limits")).json(), "task_full_min_days")
    assert (row["value"], row["set_by"]) == (80, "tenant")
    r = await client.put("/tasks/limits/task_full_min_days", json={"value": 91}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (400, "limit_invalid_value")   # aralık dışı
    r = await client.put("/tasks/limits/task_autonomy_min_score", json={"value": 90}, headers=CSRF)
    assert r.json()["error"]["code"] == "limit_invalid_value"                           # kademe 3 yalnızca sıkılaşır
    entry = next(d for tid, a, k, d in reversed(world.audit) if a == "limit.changed" and k == "task_full_min_days")
    assert entry["by"] == "kurum:u-sahip" and entry["reason"] == "kurum ayarı" and entry["new"] == 80


async def test_operator_keys_and_operator_values_are_protected(client, idp, world):
    t = await _owner(client, idp, world)
    r = await client.put("/tasks/limits/task_tpm", json={"value": 1}, headers=CSRF)
    assert r.status_code == 403                                       # platform anahtarı
    assert (await client.put("/tasks/limits/yok", json={"value": 1}, headers=CSRF)).status_code == 404
    async with world(t.id) as uow:                                    # operatör koydu
        from hisar_core.limits import Limit
        await uow.limits.change(t.id, Limit.TASK_FULL_MIN_DAYS, 10, "operator:ops@host", "pilot")
    assert _row((await client.get("/tasks/limits")).json(), "task_full_min_days")["set_by"] == "operator"
    r = await client.post("/tasks/limits/task_full_min_days/reset", json={}, headers=CSRF)
    assert r.status_code == 403                                       # operatörün değerini operatör kaldırır
    await client.put("/tasks/limits/task_full_min_days", json={"value": 5}, headers=CSRF)
    assert (await client.post("/tasks/limits/task_full_min_days/reset", json={},
                              headers=CSRF)).status_code == 204
    row = _row((await client.get("/tasks/limits")).json(), "task_full_min_days")
    assert (row["value"], row["set_by"]) == (30, None)
