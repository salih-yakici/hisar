"""voice `CallInsights`: sesli görüşmelerin listesi, ayrıntısı ve özeti (ANAYASA §9 sözleşme testi; DZ3 A1). Aynı test
sahteye (`FakeCallInsights`; görüşmeler kendi `record` / `save_analysis` yüzüyle) ve Postgres uygulamasına
(`PgCallInsights` + `PgAuditLog`; görüşmeler voice-agent'ın yazma yolu `PgCallLog` ile) karşı koşar. Postgres'te her
test kendi iki kurumuyla (paylaşılan kurumların görüşmeleri günlük sayıları etkilemesin). Sorgu ayrıntıları (huni,
aşama toplamları) ayrıca tests/contracts/voice/test_calls.py'de.

Kullanıcı tarafı — portalın Analitik › Sesli görüşmeler ekranı şuna dayanır:
- liste en yeni önce, sayfalı, toplamla; asistan, bitiş nedeni, ton, yalnızca hatalı ve kontrol maddesi (sonucuyla)
  süzer; günler kurumun saat diliminde;
- ayrıntı turlar, aşama ölçüleri, analiz ve kontrol listesiyle gelir; okumak denetime yazılır (kim); başka kurumun ya
  da olmayan görüşme `None` (portal 404);
- özet: ortalamalar, hata oranı ve aşamaları, konuşma payları, ton / konu / bitiş nedeni sayıları (konular küçük harfle
  birleşir, en çok önce), kontrol maddesi oranları, aralığın her günü (boş gün sıfır), haftalar, huni, yüzdelikler;
- başka kurumun görüşmeleri hiçbir yüzde görünmez;
- görüşme sonucu (ADR-100, GS adım 5a): ayrıntıda sonuç var / yok; CSV için dönemin şema anlık görüntüleri sürüme göre
  yeniden eskiye (denetim kaydı bir kez, kim ile) ve `(görüşme tarihi, call_id)` sırasında anahtar kümeli satırlar (kayıt
  yazmaz).
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.voice.adapters.pg_call_insights import PgCallInsights
from modules.voice.adapters.pg_calls import PgCallLog
from modules.voice.contract import CallFilter, CallInsights
from modules.voice.domain.call_analysis import CallAnalysis, CheckOutcome
from modules.voice.domain.calls import CallSummary, Turn
from tests.contracts.voice.fakes import FakeCallInsights
from tests.fixtures.db import _seed_tenant

TZ = "Europe/Istanbul"
TODAY = datetime.now(ZoneInfo(TZ)).date()


@pytest.fixture(params=["sahte", "postgres"])
async def calls(request, app_engine, owner_engine):
    """→ (okuma yüzü, yazma yüzü, tarihi değiştir, denetim okuyucu, acme, globex)."""
    if request.param == "sahte":
        fake = FakeCallInsights()

        async def move(tenant, call_id, at):
            fake.calls[call_id]["created_at"] = at

        async def viewed(tenant, action="voice.call_viewed"):
            return [(r, d["by"]) for t, a, r, d in fake.audit if t == tenant and a == action]
        yield SimpleNamespace(insights=fake, log=fake, move=move, viewed=viewed, acme=uuid4(), globex=uuid4())
        return
    owner = async_sessionmaker(owner_engine)
    a = (await _seed_tenant(owner, f"ses-{uuid4().hex[:8]}"))["tenant"]
    b = (await _seed_tenant(owner, f"ses-{uuid4().hex[:8]}"))["tenant"]
    for tenant in (a, b):                                          # tohumun görüşmesi
        async with tenant_session(owner, tenant) as s:
            await s.execute(text("DELETE FROM voice_calls WHERE tenant_id = :t"), {"t": tenant})
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)

    async def move(tenant, call_id, at):
        async with tenant_session(sessions, tenant) as s:
            await s.execute(text("UPDATE voice_calls SET created_at = :at WHERE id = :c"), {"at": at, "c": call_id})

    async def viewed(tenant, action="voice.call_viewed"):
        async with tenant_session(sessions, tenant) as s:
            rows = await s.execute(text("SELECT resource, detail->>'by' FROM audit_log WHERE tenant_id = :t "
                                        "AND action = :a ORDER BY id"), {"t": tenant, "a": action})
            return [tuple(r) for r in rows]

    class _Events:                                                 # olay yayını bu sözleşmenin konusu değil
        def __init__(self, s):
            pass

        async def publish(self, event):
            pass
    yield SimpleNamespace(insights=PgCallInsights(sessions, PgAuditLog), log=PgCallLog(sessions, events=_Events),
                          move=move,
                          viewed=viewed, acme=a, globex=b)


def _call(assistant, duration, errors, user_s, bot_s, reason="silence", turns=2, checklist=("Ad?", "Yasak?")):
    return CallSummary(assistant, duration, turns, (200, 300), (800, 900), (500, 600), reason, errors, user_s, bot_s,
                       1, (1200, 2000), (Turn("user", "Soru", 100), Turn("assistant", "Cevap", 900, True)),
                       checklist, (400, 1600, 1000), {"endpointing_wait": 300})


async def _analysed(log, tenant, call, sentiment, score, topics, checks):
    call_id = await log.record(tenant, "u-1", call, status="pending")
    await log.save_analysis(tenant, call_id, CallAnalysis("Özet", sentiment, topics, "İzin", checks, score))
    return call_id


async def test_list_detail_and_stats(calls):
    s: CallInsights = calls.insights
    a, b, log = calls.acme, calls.globex, calls.log
    first = await _analysed(log, a, _call("destek", 60.0, ("stt:x", "tts:y"), 20.0, 30.0), "positive", 0.5,
                            ("İzin", "bordro"), (CheckOutcome("Ad?", "met", "Adınız?", 0),
                                                 CheckOutcome("Yasak?", "not_applicable", "", None)))
    second = await _analysed(log, a, _call("destek", 40.0, (), 10.0, 20.0), "negative", 1.0, ("izin",),
                             (CheckOutcome("Ad?", "not_met", "", None),))
    third = await log.record(a, "u-2", _call("satis", 10.0, ("budget_exceeded",), None, None, "client_left", 0, ()))
    await log.record(b, "u-9", _call("destek", 5.0, (), 1.0, 1.0))                     # başka kurum
    now = datetime.now(UTC)
    await calls.move(a, first, now - timedelta(minutes=3))
    await calls.move(a, second, now - timedelta(minutes=2))
    await calls.move(a, third, now - timedelta(minutes=1))

    rows, total = await s.list(a, CallFilter(TODAY, TODAY), TZ)
    assert [r.id for r in rows] == [third, second, first] and total == 3                # en yeni önce
    rows, total = await s.list(a, CallFilter(TODAY, TODAY, limit=1, offset=1), TZ)
    assert [r.id for r in rows] == [second] and total == 3
    r = rows[0]
    assert (r.assistant, r.actor, r.duration_s, r.turns, r.end_reason, r.errors, r.interruptions, r.latency_avg_ms,
            r.analysis_status, r.sentiment, r.quality_score) == ("destek", "u-1", 40.0, 2, "silence", (), 1, 1200,
                                                                   "done", "negative", 1.0)
    for f, expected in ((CallFilter(TODAY, TODAY, "destek"), [second, first]),
                        (CallFilter(TODAY, TODAY, errors_only=True), [third, first]),
                        (CallFilter(TODAY, TODAY, sentiment="negative"), [second]),
                        (CallFilter(TODAY, TODAY, end_reason="client_left"), [third]),
                        (CallFilter(TODAY, TODAY, check_item="Ad?"), [second, first]),
                        (CallFilter(TODAY, TODAY, check_item="Ad?", check_result="met"), [first]),
                        (CallFilter(TODAY, TODAY, check_item="Yok", check_result="met"), []),
                        (CallFilter(TODAY - timedelta(days=5), TODAY - timedelta(days=1)), [])):
        rows, total = await s.list(a, f, TZ)
        assert ([x.id for x in rows], total) == (expected, len(expected)), f
    assert await s.list(b, CallFilter(TODAY, TODAY, "satis"), TZ) == ([], 0)

    d = await s.get(a, first, "denetci")
    assert (d.call.id, d.stt, d.llm, d.tts, d.user_talk_s, d.bot_talk_s, d.latency_p95_ms) == (
        first, (200, 300), (800, 900), (500, 600), 20.0, 30.0, 2000)
    assert (d.summary, d.topics, d.reason, d.analysis_error, d.purged) == ("Özet", ("İzin", "bordro"), "İzin", None,
                                                                           False)
    assert d.checklist == ({"item": "Ad?", "result": "met", "evidence": "Adınız?", "turn": 0},
                           {"item": "Yasak?", "result": "not_applicable", "evidence": "", "turn": None})
    assert [(t.seq, t.role, t.text, t.at_ms, t.interrupted) for t in d.turns] == [
        (0, "user", "Soru", 100, False), (1, "assistant", "Cevap", 900, True)]
    assert (d.totals, d.latency_parts) == ((400, 1600, 1000), {"endpointing_wait": 300})
    pending = await s.get(a, third, "denetci")                     # analizsiz: kontrol listesi yok, durum none
    assert (pending.call.analysis_status, pending.checklist, pending.topics, pending.summary) == ("none", (), (), None)
    assert await s.get(b, first, "u-x") is None and await s.get(a, uuid4(), "u-x") is None
    assert await calls.viewed(a) == [(str(first), "denetci"), (str(third), "denetci")]
    assert await calls.viewed(b) == []

    v = await s.stats(a, TODAY, TODAY, TZ, "destek")
    assert (v.calls, v.avg_duration_s, v.avg_turns, v.error_rate) == (2, 50.0, 2.0, 0.5)
    assert v.errors_by_stage == {"stt": 1, "tts": 1} and (v.avg_stt_ms, v.avg_llm_ms, v.avg_tts_ms) == (200, 800, 500)
    assert (v.avg_latency_ms, v.avg_interruptions) == (1200, 1.0)
    assert (v.talk_user_pct, v.talk_bot_pct, v.silence_pct) == (0.3, 0.5, 0.2)
    assert (v.avg_quality, v.analyzed, v.sentiments, v.end_reasons) == (0.75, 2, {"positive": 1, "negative": 1},
                                                                         {"silence": 2})
    assert v.topics == (("izin", 2), ("bordro", 1))                  # küçük harfle birleşir (İ → i)
    assert [(c.item, c.met, c.failed, c.not_applicable) for c in v.checks] == [("Ad?", 1, 1, 0), ("Yasak?", 0, 0, 1)]
    assert [(x.day, x.calls, x.errored, x.left) for x in v.daily] == [(TODAY, 2, 1, 0)]
    f = v.funnel
    assert (f.started, f.user_spoke, f.answered, f.clean, f.positive) == (2, 2, 2, 1, 0)
    assert v.latency_pct == {"stt": (200, 300), "llm": (800, 900), "tts": (500, 600), "total": (1200, 2000)}
    week = TODAY - timedelta(days=TODAY.weekday())
    assert [(w.week, w.positive, w.neutral, w.negative) for w in v.weekly] == [(week, 1, 0, 1)]
    assert v.avg_totals == {"stt": 400, "llm": 1600, "tts": 1000}

    failed = await s.stats(a, TODAY, TODAY, TZ, None, "Ad?", "not_met")
    assert (failed.calls, failed.funnel.positive) == (1, 0)
    other = await s.stats(a, TODAY, TODAY, TZ, "satis")
    assert other.errors_by_stage == {"other": 1} and other.talk_user_pct is None and other.silence_pct is None
    assert (other.funnel.user_spoke, other.funnel.answered) == (1, 0)                # tur yok ama kullanıcı turu var
    assert [(x.calls, x.left) for x in other.daily] == [(1, 0)]                       # hatalı: ayrıldı sayılmaz
    empty = await s.stats(b, TODAY - timedelta(days=2), TODAY, TZ, "satis")
    assert (empty.calls, empty.avg_duration_s, empty.error_rate, empty.topics, empty.weekly) == (0, None, None, (), ())
    assert [(x.day, x.calls) for x in empty.daily] == [(TODAY - timedelta(days=2 - i), 0) for i in range(3)]
    assert empty.latency_pct["total"] == (None, None)


async def test_days_follow_the_tenant_timezone(calls):
    s: CallInsights = calls.insights
    a, log = calls.acme, calls.log
    day = TODAY - timedelta(days=3)
    late = await log.record(a, "u-1", _call("gece", 9.0, (), 1.0, 1.0, "client_left"))
    # UTC'de `day` 22:30 → İstanbul'da ertesi gün 01:30
    await calls.move(a, late, datetime(day.year, day.month, day.day, 22, 30, tzinfo=UTC))
    after = day + timedelta(days=1)
    assert (await s.list(a, CallFilter(after, after, "gece"), TZ))[1] == 1
    assert (await s.list(a, CallFilter(day, day, "gece"), TZ))[1] == 0
    assert (await s.list(a, CallFilter(day, day, "gece"), "UTC"))[1] == 1
    v = await s.stats(a, day, after, TZ, "gece")
    assert [(x.day, x.calls, x.left) for x in v.daily] == [(day, 0, 0), (after, 1, 1)]


SCHEMA_V1 = {"enabled": True, "name": "anket", "fields": [
    {"key": "puan", "type": "integer", "description": "Puan", "rule": {"min": 1, "max": 10}},
    {"key": "eski", "type": "boolean", "description": "Eski alan"}]}
SCHEMA_GIZLI = {"enabled": True, "name": "anket", "fields": [{"key": "gizli", "type": "boolean", "description": "G"}]}
SCHEMA_V2 = {"enabled": True, "name": "anket", "fields": [
    {"key": "onay", "type": "boolean", "description": "Onay"},
    {"key": "puan", "type": "integer", "description": "Puan", "rule": {"min": 1, "max": 10}}]}


async def _with_outcome(log, tenant, schema, version, values):
    from modules.voice.domain.call_outcome import CallOutcome
    call = CallSummary("anket", 5.0, 1, (None, None), (None, None), (None, None), "silence", (),
                       outcome_schema=schema, assistant_version=version)
    call_id = await log.record(tenant, "u-1", call, status="pending")
    await log.save_analysis(tenant, call_id, CallAnalysis("Özet", "neutral", (), "", (), None),
                            CallOutcome(schema["name"], values, {k: {"status": "ok"} for k in values},
                                        dict.fromkeys(values, 0)))
    return call_id


async def test_outcome_detail_schemas_and_rows(calls):
    """GS adım 5a: ayrıntıda sonuç; CSV için şemalar (sürüme göre yeniden eskiye, denetim kaydı bir kez) ve anahtar
    kümeli satırlar (kayıt yazmaz); başka kurum görünmez."""
    s: CallInsights = calls.insights
    a, b, log = calls.acme, calls.globex, calls.log
    old = await _with_outcome(log, a, SCHEMA_V1, 1, {"puan": 7, "eski": True})
    new = await _with_outcome(log, a, SCHEMA_V2, 2, {"onay": True, "puan": 9})
    third = await _with_outcome(log, a, SCHEMA_V2, 2, {"onay": False, "puan": 3})
    bare = await log.record(a, "u-1", _call("anket", 5.0, (), 1.0, 1.0))               # sonuçsuz
    theirs = await _with_outcome(log, b, SCHEMA_GIZLI, 3, {"gizli": True})          # başka kurum, ayırt edici şema
    now = datetime.now(UTC)
    for i, c in enumerate((old, new, third)):
        await calls.move(a, c, now - timedelta(minutes=10 - i))
    detail = await s.get(a, new, "u-1")
    assert detail is not None and detail.outcome is not None
    assert (detail.outcome.schema_name, detail.outcome.values) == ("anket", {"onay": True, "puan": 9})
    assert (await s.get(a, bare, "u-1")).outcome is None
    schemas = await s.outcome_schemas(a, "anket", TODAY - timedelta(days=1), TODAY, TZ, "u-yonetici")
    assert [[f.key for f in x.fields] for x in schemas] == [["onay", "puan"], ["puan", "eski"]]   # yeniden eskiye
    their_schemas = await s.outcome_schemas(b, "anket", TODAY - timedelta(days=1), TODAY, TZ, "u-baska")
    assert [[f.key for f in x.fields] for x in their_schemas] == [["gizli"]]     # iki yönde: şemalar kurumun kendi
    assert await calls.viewed(a, "voice.call_outcomes_exported") == [("anket", "u-yonetici")]
    first = await s.outcome_rows(a, "anket", TODAY - timedelta(days=1), TODAY, TZ, None, 2)
    assert [r.outcome.call_id for r in first] == [old, new] and first[0].call_at < first[1].call_at
    rest = await s.outcome_rows(a, "anket", TODAY - timedelta(days=1), TODAY, TZ,
                                (first[-1].call_at, first[-1].outcome.call_id), 2)
    assert [r.outcome.call_id for r in rest] == [third]
    assert await calls.viewed(a, "voice.call_outcomes_exported") == [("anket", "u-yonetici")]   # satırlar kayıt yazmaz
    their_rows = await s.outcome_rows(b, "anket", TODAY - timedelta(days=1), TODAY, TZ, None, 10)
    assert [r.outcome.call_id for r in their_rows] == [theirs]                      # başka kurum ayrı
