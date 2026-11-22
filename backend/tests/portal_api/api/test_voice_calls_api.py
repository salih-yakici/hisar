"""Analitik › Sesli görüşmeler (SES S6b): portal yalnızca yetki, biçim ve kişi adı (sorgular sözleşme testinde).
Yalnızca owner / admin; üye 403; başka kurumun görüşmesi 404; ayrıntıyı açan kişi denetime gider; tarih aralığı
sınırlı; saklama süresi yanıtta."""
import uuid
from datetime import UTC, date, datetime

from hisar_core.identity import Role
from hisar_core.limits import Limit
from modules.voice.contract import CallDay, CallDetail, CallFunnel, CallRow, CallStatsView, CallTurnView, CallWeek
from tests.contracts.platform.fakes import claims

from .conftest import sign_in
from .test_chat_api import _setup

CALL = CallRow(uuid.uuid4(), "destek", "u-acme", datetime(2026, 11, 10, 9, tzinfo=UTC), 42.0, 3, "silence",
               ("stt:x",), 1, 1200, "done", "olumlu", 0.5)


class Insights:
    def __init__(self):
        self.viewed, self.filters, self.timezones = [], [], []

    async def list(self, tenant_id, f, timezone):
        self.filters.append(f)
        self.timezones.append(timezone)
        return [CALL], 1

    async def get(self, tenant_id, call_id, viewer):
        if call_id != CALL.id:
            return None
        self.viewed.append(viewer)
        return CallDetail(CALL, (200, 300), (800, None), (None, None), 10.0, 20.0, 1900, "Özet", ("izin",), "İzin",
                          ({"item": "Ad?", "result": "uydu", "evidence": "Adınız?", "turn": 0}, {"item": "Yasak?"}),
                          None, False, (CallTurnView(0, "assistant", "Adınız?", 0, False),
                                        CallTurnView(1, "user", "Ali", 1500, False)),
                          latency_parts={"endpointing_wait": 300, "sentence_aggregation": 650})

    async def stats(self, tenant_id, start, end, timezone, assistant=None, check_item=None, check_result=None):
        self.filters.append(("stats", check_item, check_result))
        self.timezones.append(timezone)
        return CallStatsView(1, 42.0, 3.0, 1.0, {"stt": 1}, 200, 800, None, 1200, 1.0, 0.24, 0.48, 0.28, 0.5, 1,
                             {"silence": 1}, {"olumlu": 1}, (("izin", 1),), (), (CallDay(start, 1, 1, 0),),
                             CallFunnel(1, 1, 1, 0, 0), {"stt": (200, 300), "total": (1200, None)},
                             (CallWeek(start, 1, 0, 0),))


class Limits:
    async def get(self, tenant_id, limit):
        return {Limit.VOICE_CALL_RETENTION_DAYS: 30}[limit]


def _wire(client):
    from apps.portal_api.wiring.voice import get_call_insights, get_voice_limits
    insights = Insights()
    client._transport.app.dependency_overrides[get_call_insights] = lambda: insights
    client._transport.app.dependency_overrides[get_voice_limits] = lambda: Limits()
    return insights


async def test_admin_reads_calls_member_cannot(client, idp, world):
    insights = _wire(client)
    t = await _setup(client, idp, world)
    page = (await client.get("/voice/calls?start=2026-11-01&end=2026-11-10&assistant=destek&errors=true")).json()
    assert page["total"] == 1 and page["retention_days"] == 30
    assert page["items"][0]["actor"] == "u-acme@test" and page["items"][0]["errors"] == ["stt:x"]
    f = insights.filters[0]
    assert (f.start, f.end, f.assistant, f.errors_only) == (date(2026, 11, 1), date(2026, 11, 10), "destek", True)
    detail = (await client.get(f"/voice/calls/{CALL.id}")).json()
    assert [(x["role"], x["text"]) for x in detail["transcript"]] == [("assistant", "Adınız?"), ("user", "Ali")]
    assert detail["checklist"][1] == {"item": "Yasak?", "result": None, "evidence": "", "turn": None}
    assert detail["stt"] == {"avg_ms": 200, "max_ms": 300, "total_ms": None} and insights.viewed == ["u-acme"]
    assert detail["latency_parts"] == {"endpointing_wait": 300, "sentence_aggregation": 650}
    assert (await client.get(f"/voice/calls/{uuid.uuid4()}")).status_code == 404
    summary = (await client.get("/voice/calls/summary?check=Ad%3F&check_result=uymadi")).json()
    assert summary["calls"] == 1 and summary["topics"] == [["izin", 1]] and len(summary["daily"]) == 1
    assert summary["funnel"] == {"started": 1, "user_spoke": 1, "answered": 1, "clean": 0, "positive": 0}
    assert summary["latency_pct"]["stt"] == {"p50_ms": 200, "p95_ms": 300} and summary["weekly"][0]["olumlu"] == 1
    assert insights.filters[-1] == ("stats", "Ad?", "uymadi")
    await client.get("/voice/calls?check=Ad%3F&check_result=uymadi")
    assert (insights.filters[-1].check_item, insights.filters[-1].check_result) == ("Ad?", "uymadi")
    assert (await client.get("/voice/calls?start=2025-01-01&end=2026-11-10")).status_code == 422
    assert (await client.get("/voice/calls?start=2026-11-10&end=2026-11-01")).status_code == 422

    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    for path in ("/voice/calls", "/voice/calls/summary", f"/voice/calls/{CALL.id}"):
        assert (await client.get(path)).status_code == 403
    assert insights.viewed == ["u-acme"]
