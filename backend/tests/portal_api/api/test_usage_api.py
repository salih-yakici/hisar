"""HTTP sözleşmesi: kullanım (ADR-018) — kurum takımına süzülü, yalnızca yönetici."""
from hisar_core.identity import Role

from ..fakes import claims
from .conftest import CSRF, sign_in
from .test_assistants_api import _create, _setup


async def test_usage_report_for_own_team_and_assistant_tags(client, idp, world, usage):
    t = await _setup(client, idp, world)
    await _create(client, [])
    r = await client.get("/usage", params={"start": "2026-10-01", "end": "2026-10-04"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert usage.team_calls == ["team-acme"]
    assert usage.tag_calls == [[f"t:{t.id}:assistant:ik-asistani"]]           # yalnızca kendi etiketi
    assert len(body["daily"]) == 4 and body["totals"]["requests"] == 4 and body["totals"]["tokens"] == 50
    from portal_api.dependencies import get_model_catalog
    assert body["by_model"][0]["name"] == get_model_catalog().name("strong")   # eski rol adı → güncel bp- adı
    assert body["by_assistant"] == [{"name": "İK Asistanı", "kind": "", "metrics": body["by_assistant"][0]["metrics"]}]


async def test_member_cannot_see_usage_and_range_validated(client, idp, world):
    t = await _setup(client, idp, world)
    r = await client.get("/usage", params={"start": "2026-10-05", "end": "2026-10-01"})
    assert r.json()["error"]["code"] == "validation_error"
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye", "acme"))
    assert (await client.get("/usage")).json()["error"]["code"] == "forbidden"
    assert CSRF  # GET'te CSRF gerekmez


async def test_tenant_without_team_gets_empty_report(client, idp, world, usage):
    await _setup(client, idp, world)
    world.team_ids.clear()
    r = await client.get("/usage")
    assert r.status_code == 200 and r.json()["totals"]["requests"] == 0 and usage.team_calls == []
