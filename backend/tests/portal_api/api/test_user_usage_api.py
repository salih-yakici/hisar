"""KK HTTP sözleşmesi: kişi başına kullanım (owner/admin), kişinin kendi aylık kullanımı (herkes), aylık bütçe
ayarı (kurum sahibi, platform aralığında; değer `/usage/me`'ye yansır)."""
from datetime import UTC, datetime

from hisar_core.identity import Role
from modules.platform.contract import DayUsage, Metrics

from ..fakes import claims
from .conftest import CSRF, sign_in
from .test_assistants_api import _setup


def _stats(subject, prompt, completion, **kw):
    return {"user_subject": subject, "runs": 4, "prompt_tokens": prompt, "completion_tokens": completion,
            "errors": 1, "assistants": 2, "last_at": datetime(2026, 10, 11, 9, 5, tzinfo=UTC)} | kw


async def test_users_breakdown_with_email_month_and_spend(client, idp, world, usage):
    t = await _setup(client, idp, world)                                      # u-acme: admin
    ayse = world.add_user(t, "u-ayse", role=Role.MEMBER)
    world.run_stats = {t.id: {"users": [_stats("u-ayse", 9000, 1000), _stats("u-gitti", 50, 50)],
                              "month_tokens": {"u-ayse": 4000}}}

    async def team_days(team_id, start, end):          # sohbet modeli 10.000 token 2,0 · gömme ortalamaya girmez
        return [DayUsage(end, Metrics(), {"hisar-qwen": Metrics(1, 0, 8000, 2000, 2.0),
                                          "hisar-bge-m3": Metrics(1, 0, 90000, 0, 0.01)})]
    usage.team_days = team_days
    r = await client.get("/usage/users", params={"start": "2026-10-01", "end": "2026-10-11"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert (body["monthly_tokens"], body["warn_pct"]) == (0, 80) and body["members"] >= 2
    first, gone = body["users"]
    assert first["user_id"] == str(ayse.id) and first["email"] == "u-ayse@test" and first["role"] == "member"
    assert (first["tokens"], first["month_tokens"], first["spend"]) == (10000, 4000, 2.0)
    assert gone["email"] is None and gone["month_tokens"] == 0                # üyelerde yok: kimlik gösterilmez
    await sign_in(client, idp, claims("u-ayse", "acme"))
    assert (await client.get("/usage/users")).json()["error"]["code"] == "forbidden"


async def test_owner_sets_monthly_budget_and_member_sees_own_usage(client, idp, world):
    t = await _setup(client, idp, world)
    world.add_user(t, "u-sahip", role=Role.OWNER)
    world.add_user(t, "u-ayse", role=Role.MEMBER)
    world.run_stats = {t.id: {"month_tokens": {"u-ayse": 85000, "u-baska": 1}}}
    await sign_in(client, idp, claims("u-ayse", "acme"))
    assert (await client.get("/usage/me")).json() == {"month_tokens": 0, "monthly_tokens": 0, "warn_pct": 80}
    assert (await client.get("/usage/limits")).json()["error"]["code"] == "forbidden"

    await sign_in(client, idp, claims("u-sahip", "acme"))
    rows = {r["key"]: r for r in (await client.get("/usage/limits")).json()}
    assert set(rows) == {"user_monthly_tokens", "user_budget_warn_pct"}
    assert rows["user_monthly_tokens"]["editable"] and rows["user_monthly_tokens"]["group"] == "user_budget"
    r = await client.put("/usage/limits/user_monthly_tokens", json={"value": 100000}, headers=CSRF)
    assert r.status_code == 204, r.text
    r = await client.put("/usage/limits/user_budget_warn_pct", json={"value": 30}, headers=CSRF)
    assert r.json()["error"]["code"] == "limit_invalid_value"                 # aralık 50–100
    assert (await client.put("/usage/limits/task_tpm", json={"value": 1}, headers=CSRF)).status_code == 403

    await sign_in(client, idp, claims("u-ayse", "acme"))
    assert (await client.get("/usage/me")).json() == {"month_tokens": 85000, "monthly_tokens": 100000,
                                                      "warn_pct": 80}
