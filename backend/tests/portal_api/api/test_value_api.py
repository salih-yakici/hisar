"""KK-C HTTP sözleşmesi: değer raporu — asistan başına iş, yazma, görev, beğeni; tahmini süre (iş × dakika), dakika
kurumun girdiği ya da önerilen varsayılan; önceki dönem; yalnızca owner/admin; dakika 0–600, boş = varsayılana dön."""
from hisar_core.identity import Role
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_assistants_api import _create, _setup


async def test_value_report_and_minutes(client, idp, world):
    t = await _setup(client, idp, world)
    a = await _create(client, [])
    slug = a["slug"]
    world.run_stats = {t.id: {"value": [{"assistant_slug": slug, "done": 30, "task_runs": 4, "people": 3},
                                        {"assistant_slug": "general-assistant", "done": 12, "task_runs": 0,
                                         "people": 5}]}}
    world.write_counts = {t.id: {"writes": {slug: (6, 1)}, "auto": 2}}
    r = await client.get("/usage/value", params={"start": "2026-10-01", "end": "2026-10-30"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["default_minutes"] == 10
    first, general = body["assistants"]
    assert (first["slug"], first["done"], first["writes"], first["rejected"], first["minutes"], first["custom"],
            first["hours"]) == (slug, 30, 6, 1, 10, False, 5.0)
    assert general["name"] == "Genel asistan" and general["assistant_id"] is None and general["hours"] == 2.0
    assert body["totals"]["hours"] == 7.0 and body["totals"]["done"] == 42 and body["totals"]["auto_writes"] == 2

    url = f"/usage/value/{a['id']}"
    assert (await client.put(url, json={"minutes": 601}, headers=CSRF)).status_code == 422
    assert (await client.put(url, json={"minutes": 40}, headers=CSRF)).status_code == 204
    row = (await client.get("/usage/value")).json()["assistants"][0]
    assert (row["minutes"], row["custom"], row["hours"]) == (40, True, 20.0)
    assert (await client.put(url, json={"minutes": None}, headers=CSRF)).status_code == 204
    assert (await client.get("/usage/value")).json()["assistants"][0]["custom"] is False

    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    assert (await client.get("/usage/value")).json()["error"]["code"] == "forbidden"
    assert (await client.put(url, json={"minutes": 5}, headers=CSRF)).json()["error"]["code"] == "forbidden"
