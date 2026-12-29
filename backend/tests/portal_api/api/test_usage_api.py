"""HTTP sözleşmesi: kullanım (ADR-018) — kurum takımına süzülü, yalnızca yönetici."""
import pytest

from hisar_core.identity import Role
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_assistants_api import _create, _setup


async def test_usage_report_for_own_team_and_assistant_tags(client, idp, world, usage):
    t = await _setup(client, idp, world)
    await _create(client, [])
    r = await client.get("/usage", params={"start": "2026-10-01", "end": "2026-10-04"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert usage.team_calls == ["team-acme"]
    assert usage.tag_calls == [[f"t:{t.id}:assistant:{s}" for s in ("document-assistant", "general-assistant",
                                                                    "ik-asistani")]]   # yalnızca kendi etiketleri
    assert len(body["daily"]) == 4 and body["totals"]["requests"] == 4 and body["totals"]["tokens"] == 50
    from apps.shared.wiring.catalog import get_model_catalog
    assert body["by_model"][0]["name"] == get_model_catalog().name("strong")   # eski rol adı → güncel hisar- adı
    assert sorted((a["name"], a["ref"]) for a in body["by_assistant"]) == [
        ("Doküman asistanı", "document-assistant"), ("Genel asistan", "general-assistant"), ("İK Asistanı", "ik-asistani")]
    await client.put("/tenants/me/general-assistant", json={"enabled": True, "name": "Ada"}, headers=CSRF)
    renamed = (await client.get("/usage", params={"start": "2026-10-01", "end": "2026-10-04"})).json()["by_assistant"]
    assert {a["ref"]: a["name"] for a in renamed}["general-assistant"] == "Ada"            # kurumun verdiği ad (IKK)


async def test_member_cannot_see_usage_and_range_validated(client, idp, world):
    t = await _setup(client, idp, world)
    r = await client.get("/usage", params={"start": "2026-10-05", "end": "2026-10-01"})
    assert r.json()["error"]["code"] == "validation_error"
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    assert (await client.get("/usage")).json()["error"]["code"] == "forbidden"
    assert CSRF  # GET'te CSRF gerekmez


async def test_tenant_without_team_gets_empty_report(client, idp, world, usage):
    await _setup(client, idp, world)
    world.team_ids.clear()
    r = await client.get("/usage")
    assert r.status_code == 200 and r.json()["totals"]["requests"] == 0 and usage.team_calls == []


async def test_usage_is_shown_at_customer_price_with_monthly_budget(client, idp, world, usage, gateway):
    """ADR-030: harcama kurum fiyatıyla (liste × çarpan); aylık bütçe ve bu ayki harcama da."""
    from modules.platform.domain.billing import Billing

    t = await _setup(client, idp, world)
    world.billing = {t.id: Billing(price_factor=0.5, monthly_budget=100)}
    gateway.month_spend = 8.0
    body = (await client.get("/usage", params={"start": "2026-10-01", "end": "2026-10-04"})).json()
    assert body["totals"]["spend"] == pytest.approx(0.1)                    # sahte kaynak 0,2 liste
    assert body["daily"][-1]["metrics"]["spend"] == pytest.approx(0.1)
    assert (body["monthly_budget"], body["month_spend"]) == (100, 4.0)


async def test_assistant_health_is_contentless_named_and_admin_only(client, idp, world):
    """ADR-031: gecikme, sonuç, hata kategorisi, koruma etiketi, bağlı sistem; yalnızca owner/admin."""
    from datetime import UTC, datetime

    t = await _setup(client, idp, world)
    await _create(client, [])
    world.run_stats = {t.id: {
        "per_assistant": [{"assistant_slug": "ik-asistani", "runs": 10, "answered": 6, "not_found": 2, "errors": 2,
                           "avg_ms": 2100, "p95_ms": 7400},
                          {"assistant_slug": "document-assistant", "runs": 1, "answered": 1, "not_found": 0,
                           "errors": 0, "avg_ms": 900, "p95_ms": 900}],
        "categories": [{"assistant_slug": "ik-asistani", "error_category": "guard", "n": 1},
                       {"assistant_slug": "ik-asistani", "error_category": "limit", "n": 1}],
        "guards": [{"rule": "TCKN", "n": 1}],
        "reliability": [{"reason": "announced_action", "n": 3}],
        "connections": [{"connection": "İK Sistemi", "calls": 4, "failed": 1, "unreachable": 1, "tool_error": 0,
                         "timeout": 0}],
        "recent": [{"started_at": datetime(2026, 10, 6, 9, tzinfo=UTC), "assistant_slug": "ik-asistani",
                    "error_code": "content_blocked", "error_category": "guard", "guard_rule": "TCKN",
                    "request_id": "ab" * 16}],
    }}
    r = await client.get("/usage/assistant-health")
    assert r.status_code == 200, r.text
    body = r.json()
    ik, doc = body["assistants"]
    assert (ik["name"], ik["not_found"], ik["p95_ms"]) == ("İK Asistanı", 2, 7400)
    assert ik["errors_by_category"] == {"guard": 1, "limit": 1} and doc["name"] == "Doküman asistanı"
    assert body["guard_blocks"] == [{"rule": "TCKN", "count": 1}]
    assert body["reliability"] == [{"reason": "announced_action", "count": 3}]       # DG
    assert body["connections"][0]["failures_by_reason"] == {"unreachable": 1}
    assert body["recent_errors"][0]["request_id"] == "ab" * 16 and body["retention_days"] == 90

    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    assert (await client.get("/usage/assistant-health")).json()["error"]["code"] == "forbidden"


async def test_usage_patterns_activity_channels_topics_events_admin_only(client, idp, world):
    """Analitik genel bakış desenleri: gün × saat, günlük kanal, kurum geneli konular (soru konuları açıksa, asistan
    adıyla, asistana süzülür), dönemde yayınlanan asistan işareti; yalnızca owner/admin."""
    from datetime import date

    t = await _setup(client, idp, world)
    await _create(client, [])
    world.run_stats = {t.id: {"activity": [{"dow": 1, "hour": 10, "runs": 7}],
                              "channels": [{"day": date(2026, 11, 9), "channel": "portal", "runs": 5}]}}
    world.question_topics = {t.id: {"ik-asistani": [{"label": "Yıllık izin kaç gün?", "questions": 12, "people": 5,
                                                     "not_found": 1}],
                                    "satis": [{"label": "Teklif?", "questions": 30, "people": 4, "not_found": 9}]}}
    body = (await client.get("/usage/patterns")).json()
    assert body["activity"] == [{"dow": 1, "hour": 10, "runs": 7}]
    assert body["channels"] == [{"day": "2026-11-09", "channel": "portal", "runs": 5}]
    assert body["topics_enabled"] is False and body["topics"] == []
    world.question_settings[t.id] = (True, "s", "u", None)
    body = (await client.get("/usage/patterns")).json()
    assert [(x["assistant_slug"], x["questions"]) for x in body["topics"]] == [("satis", 30), ("ik-asistani", 12)]
    assert body["topics"][1]["assistant_name"] == "İK Asistanı"
    only = (await client.get("/usage/patterns?assistant=ik-asistani")).json()
    assert [x["assistant_slug"] for x in only["topics"]] == ["ik-asistani"]
    assert isinstance(body["events"], list)

    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    assert (await client.get("/usage/patterns")).json()["error"]["code"] == "forbidden"
