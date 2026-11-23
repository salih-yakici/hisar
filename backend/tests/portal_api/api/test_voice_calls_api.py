"""Analitik › Sesli görüşmeler (SES S6b): portal yalnızca yetki, biçim ve kişi adı (sorgular sözleşme testinde).
Yalnızca owner / admin; üye 403; başka kurumun görüşmesi 404; ayrıntıyı açan kişi denetime gider; tarih aralığı
sınırlı; saklama süresi yanıtta."""
import uuid
from datetime import UTC, date, datetime, timedelta

from hisar_core.identity import Role
from hisar_core.limits import Limit
from modules.voice.domain.calls import CallSummary, Turn
from tests.contracts.platform.fakes import claims
from tests.contracts.voice.fakes import FakeCallInsights

from .conftest import sign_in
from .test_chat_api import _setup

DAY = date.today() - timedelta(days=2)
CALL = CallSummary("destek", 42.0, 3, (200, 300), (800, None), (None, None), "silence", ("stt:x",), 10.0, 20.0, 1,
                   (1200, 1900), (Turn("assistant", "Adınız?", 0), Turn("user", "Ali", 1500)),
                   latency_parts={"endpointing_wait": 300, "sentence_aggregation": 650})


async def _seed(insights, tenant_id):
    """Analizi biten görüşme (kontrol maddelerinden biri sonuçsuz), iki gün önce."""
    call_id = await insights.record(tenant_id, "u-acme", CALL)
    insights.calls[call_id].update(
        created_at=datetime(DAY.year, DAY.month, DAY.day, 9, tzinfo=UTC), analysis_status="done", sentiment="olumlu",
        quality_score=0.5, summary="Özet", topics=("izin",), reason="İzin",
        checklist=[{"item": "Ad?", "result": "uydu", "evidence": "Adınız?", "turn": 0}, {"item": "Yasak?"}])
    return call_id


class Limits:
    async def get(self, tenant_id, limit):
        return {Limit.VOICE_CALL_RETENTION_DAYS: 30}[limit]


def _wire(client):
    from apps.portal_api.wiring.voice import get_call_insights, get_voice_limits
    insights = FakeCallInsights()
    client._transport.app.dependency_overrides[get_call_insights] = lambda: insights
    client._transport.app.dependency_overrides[get_voice_limits] = lambda: Limits()
    return insights


async def test_admin_reads_calls_member_cannot(client, idp, world):
    insights = _wire(client)
    t = await _setup(client, idp, world)
    call_id = await _seed(insights, t.id)
    start = DAY - timedelta(days=9)
    page = (await client.get(f"/voice/calls?start={start}&end={DAY}&assistant=destek&errors=true")).json()
    assert page["total"] == 1 and page["retention_days"] == 30
    assert page["items"][0]["actor"] == "u-acme@test" and page["items"][0]["errors"] == ["stt:x"]
    f = insights.filters[0]
    assert (f.start, f.end, f.assistant, f.errors_only) == (start, DAY, "destek", True)
    detail = (await client.get(f"/voice/calls/{call_id}")).json()
    assert [(x["role"], x["text"]) for x in detail["transcript"]] == [("assistant", "Adınız?"), ("user", "Ali")]
    assert detail["checklist"][1] == {"item": "Yasak?", "result": None, "evidence": "", "turn": None}
    assert detail["stt"] == {"avg_ms": 200, "max_ms": 300, "total_ms": None} and [d["by"] for *_, d in insights.audit] == ["u-acme"]
    assert detail["latency_parts"] == {"endpointing_wait": 300, "sentence_aggregation": 650}
    assert (await client.get(f"/voice/calls/{uuid.uuid4()}")).status_code == 404
    summary = (await client.get("/voice/calls/summary?check=Ad%3F&check_result=uydu")).json()
    assert summary["calls"] == 1 and summary["topics"] == [["izin", 1]] and len(summary["daily"]) == 30
    assert summary["funnel"] == {"started": 1, "user_spoke": 1, "answered": 1, "clean": 0, "positive": 0}
    assert summary["latency_pct"]["stt"] == {"p50_ms": 200, "p95_ms": 300} and summary["weekly"][0]["olumlu"] == 1
    assert insights.filters[-1] == ("stats", "Ad?", "uydu")
    await client.get("/voice/calls?check=Ad%3F&check_result=uymadi")
    assert (insights.filters[-1].check_item, insights.filters[-1].check_result) == ("Ad?", "uymadi")
    assert (await client.get(f"/voice/calls?start={DAY - timedelta(days=400)}&end={DAY}")).status_code == 422
    assert (await client.get(f"/voice/calls?start={DAY}&end={start}")).status_code == 422

    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    for path in ("/voice/calls", "/voice/calls/summary", f"/voice/calls/{call_id}"):
        assert (await client.get(path)).status_code == 403
    assert [d["by"] for *_, d in insights.audit] == ["u-acme"]
