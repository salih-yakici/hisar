"""voice `PgCallLog` (SES S6, S6b; göç 0091, 0092): üst veri, konuşma ölçüleri ve turlar aynı transaction'da; satır ve
turlar kendi kurumunda görünür (RLS), bitiş nedeni kısıtlı. Saklama: süresi dolan görüşmenin turları ve analiz metni
silinir, üst veri ve puan kalır; yeni görüşmeye dokunulmaz."""
from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from modules.voice.adapters.pg_calls import PgCallLog
from modules.voice.domain.calls import CallSummary, Turn

TZ = "Europe/Istanbul"            # kurumun saat dilimi: günler bu dilimle (DZ3 A5)


def _today() -> date:
    """Kurumun bugünü (sürecin günü değil): kayıtlar şimdi yazılır, günler kurum diliminde sayılır."""
    return datetime.now(ZoneInfo(TZ)).date()


CALL = CallSummary("destek", 42.4, 3, (210, 400), (900, None), (None, None), "silence", ("budget_exceeded",))


async def test_call_is_recorded_per_tenant(app_engine, tenants):
    a, b = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    log = PgCallLog(sessions)
    try:
        await log.record(a, "u-1", CALL)
        async with tenant_session(sessions, a) as s:
            row = (await s.execute(text("SELECT assistant, actor, duration_s, turns, stt_avg_ms, llm_max_ms, "
                                        "tts_avg_ms, end_reason, errors FROM voice_calls WHERE actor = 'u-1'"))).one()
        assert tuple(row) == ("destek", "u-1", 42.4, 3, 210, None, None, "silence", ["budget_exceeded"])
        async with tenant_session(sessions, b) as s:
            assert (await s.execute(text("SELECT count(*) FROM voice_calls WHERE actor = 'u-1'"))).scalar_one() == 0
        with pytest.raises(DBAPIError):
            await log.record(a, "u-1", CallSummary("destek", 1, 0, (None, None), (None, None), (None, None),
                                                   "bilinmez", ()))
    finally:
        async with tenant_session(sessions, a) as s:
            await s.execute(text("DELETE FROM voice_calls WHERE actor = 'u-1'"))


async def test_turns_are_stored_with_the_call_and_purged_after_retention(app_engine, tenants):
    a, b = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    log = PgCallLog(sessions)
    call = CallSummary("destek", 20.0, 1, (None, None), (None, None), (None, None), "silence", ("stt:x",),
                       8.5, 6.0, 1, (1100, 1800),
                       (Turn("assistant", "Merhaba", 300), Turn("user", "İzin kaç gün?", 2000),
                        Turn("assistant", "On dört", 4000, True)))
    try:
        old, new = await log.record(a, "u-2", call), await log.record(a, "u-2", call)
        async with tenant_session(sessions, a) as s:
            rows = (await s.execute(text("SELECT seq, role, text, at_ms, interrupted FROM voice_call_turns "
                                         "WHERE call_id = :c ORDER BY seq"), {"c": new})).all()
            metrics = (await s.execute(text("SELECT user_talk_s, bot_talk_s, interruptions, latency_avg_ms, "
                                            "latency_p95_ms, analysis_status FROM voice_calls WHERE id = :c"),
                                       {"c": new})).one()
            await s.execute(text("UPDATE voice_calls SET created_at = now() - interval '31 days', summary = 'özet', "
                                 "sentiment = 'positive', quality_score = 0.5, topics = '{izin}' WHERE id = :c"),
                            {"c": old})
        assert [tuple(r) for r in rows] == [(0, "assistant", "Merhaba", 300, False), (1, "user", "İzin kaç gün?",
                                            2000, False), (2, "assistant", "On dört", 4000, True)]
        assert tuple(metrics) == (8.5, 6.0, 1, 1100, 1800, "none")
        async with tenant_session(sessions, b) as s:
            assert (await s.execute(text("SELECT count(*) FROM voice_call_turns WHERE call_id = :c"),
                                    {"c": new})).scalar_one() == 0
            with pytest.raises(DBAPIError):
                await s.execute(text("INSERT INTO voice_call_turns (tenant_id, call_id, seq, role, text, at_ms) "
                                     "VALUES (:t, :c, 9, 'user', 'x', 1)"), {"t": a, "c": new})
        assert await log.purge_transcripts(b, 30) == 0
        assert await log.purge_transcripts(a, 30) == 1
        assert await log.purge_transcripts(a, 30) == 0
        async with tenant_session(sessions, a) as s:
            left = dict((await s.execute(text("SELECT call_id, count(*) FROM voice_call_turns WHERE call_id IN "
                                              "(:o, :n) GROUP BY call_id"), {"o": old, "n": new})).all())
            purged = (await s.execute(text("SELECT summary, topics, sentiment, quality_score, duration_s, "
                                           "transcript_purged_at IS NOT NULL FROM voice_calls WHERE id = :c"),
                                      {"c": old})).one()
        assert left == {new: 3}
        assert tuple(purged) == (None, [], "positive", 0.5, 20.0, True)
    finally:
        async with tenant_session(sessions, a) as s:
            await s.execute(text("DELETE FROM voice_calls WHERE actor = 'u-2'"))


async def test_analysis_is_queued_with_the_call_and_saved_or_failed(app_engine, tenants):
    """Analiz işi kayıtla aynı transaction'da kuyruğa; bekleyen analiz turlar ve kontrol listesiyle okunur, sonuç
    yazılınca anahtar silinir; başarısızlık kodu yazılır; analiz bitmiş görüşme bir daha okunmaz."""
    from hisar_core.jobs import Job
    from modules.voice.domain.call_analysis import CallAnalysis, CheckOutcome
    a = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    queued = []

    class Jobs:
        def __init__(self, s):
            self.s = s

        async def enqueue(self, job):
            queued.append(job)
    log = PgCallLog(sessions, Jobs)
    call = CallSummary("destek", 9.0, 1, (None, None), (None, None), (None, None), "silence", (),
                       transcript=(Turn("user", "İzin?", 100), Turn("assistant", "On dört.", 900)),
                       checklist=("Ad soruldu mu?",))
    import uuid
    ok, bad = uuid.uuid4(), uuid.uuid4()
    job = Job("hisar-voice", "voice.call", "voice.call_analysis", f"voice-call:{ok}", (a, ok))
    try:
        await log.record(a, "u-3", call, ok, "pending", "mühürlü", job)
        await log.record(a, "u-3", call, bad, "pending", "mühürlü", job)
        assert len(queued) == 2
        p = await log.pending(a, ok)
        assert (p.key_sealed, p.checklist, [t.text for t in p.turns]) == ("mühürlü", ("Ad soruldu mu?",),
                                                                          ["İzin?", "On dört."])
        await log.save_analysis(a, ok, CallAnalysis("Özet", "positive", ("izin",), "İzin",
                                                    (CheckOutcome("Ad soruldu mu?", "not_met", "", None),), 0.0))
        await log.fail_analysis(a, bad, "invalid_api_key")
        assert await log.pending(a, ok) is None and await log.pending(a, bad) is None
        async with tenant_session(sessions, a) as s:
            rows = {r.id: r for r in (await s.execute(text(
                "SELECT id, analysis_status, analysis_error, key_sealed, summary, topics, quality_score, checklist "
                "FROM voice_calls WHERE actor = 'u-3'"))).all()}
        assert (rows[ok].analysis_status, rows[ok].key_sealed, rows[ok].summary, rows[ok].topics,
                rows[ok].quality_score) == ("done", None, "Özet", ["izin"], 0.0)
        assert rows[ok].checklist == [{"item": "Ad soruldu mu?", "result": "not_met", "evidence": "", "turn": None}]
        assert (rows[bad].analysis_status, rows[bad].analysis_error, rows[bad].key_sealed) == (
            "failed", "invalid_api_key", None)
    finally:
        async with tenant_session(sessions, a) as s:
            await s.execute(text("DELETE FROM voice_calls WHERE actor = 'u-3'"))


async def test_insights_list_detail_and_stats(app_engine, tenants):
    """Liste filtrelenir ve sayfalanır, ayrıntı turlarla gelir ve denetim kaydı yazar, özet sayıları doğru; başka
    kurum görmez."""
    import uuid

    from modules.platform.adapters.pg_audit import PgAuditLog
    from modules.voice.adapters.pg_call_insights import PgCallInsights
    from modules.voice.contract import CallFilter
    a, b = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    log, insights = PgCallLog(sessions), PgCallInsights(sessions, PgAuditLog)
    today = _today()

    def call(assistant, duration, errors, user_s, bot_s):
        return CallSummary(assistant, duration, 2, (200, 300), (800, 900), (500, 600), "silence", errors, user_s,
                           bot_s, 1, (1200, 2000), (Turn("user", "Soru", 100), Turn("assistant", "Cevap", 900)))
    try:
        first = await log.record(a, "u-4", call("destek", 60.0, ("stt:x", "tts:y"), 20.0, 30.0))
        second = await log.record(a, "u-4", call("destek", 40.0, (), 10.0, 20.0))
        await log.record(a, "u-4", call("satis", 10.0, ("budget_exceeded",), None, None))
        async with tenant_session(sessions, a) as s:
            await s.execute(text("UPDATE voice_calls SET analysis_status = 'done', sentiment = 'positive', "
                                 "quality_score = 0.5, topics = '{İzin,bordro}', checklist = CAST(:c AS jsonb) "
                                 "WHERE id = :id"),
                            {"id": first, "c": '[{"item": "Ad?", "result": "met"}, {"item": "Yasak?", '
                                                '"result": "not_applicable"}]'})
            await s.execute(text("UPDATE voice_calls SET analysis_status = 'done', sentiment = 'negative', "
                                 "quality_score = 1.0, topics = '{izin}', checklist = CAST(:c AS jsonb) WHERE id = :id"),
                            {"id": second, "c": '[{"item": "Ad?", "result": "not_met"}]'})
        rows, total = await insights.list(a, CallFilter(today, today, "destek", limit=1), TZ)
        assert total == 2 and len(rows) == 1 and rows[0].assistant == "destek"
        rows, total = await insights.list(a, CallFilter(today, today, errors_only=True), TZ)
        assert {r.assistant for r in rows if r.actor == "u-4"} == {"destek", "satis"}
        rows, _ = await insights.list(a, CallFilter(today, today, sentiment="negative"), TZ)
        assert [r.id for r in rows if r.actor == "u-4"] == [second]
        assert (await insights.list(b, CallFilter(today, today, "destek"), TZ))[1] == 0
        assert await insights.get(b, first, "u-x") is None
        d = await insights.get(a, first, "denetci")
        assert [t.text for t in d.turns] == ["Soru", "Cevap"] and d.topics == ("İzin", "bordro") and not d.purged
        assert d.checklist[0] == {"item": "Ad?", "result": "met"}
        async with tenant_session(sessions, a) as s:
            audit = (await s.execute(text("SELECT detail->>'by' FROM audit_log WHERE action = 'voice.call_viewed' "
                                          "AND resource = :r"), {"r": str(first)})).scalar_one()
        assert audit == "denetci"
        v = await insights.stats(a, today, today, TZ, "destek")
        assert (v.calls, v.avg_duration_s, v.avg_turns, v.error_rate) == (2, 50.0, 2.0, 0.5)
        assert v.errors_by_stage == {"stt": 1, "tts": 1} and v.avg_stt_ms == 200 and v.avg_latency_ms == 1200
        assert (v.talk_user_pct, v.talk_bot_pct, v.silence_pct) == (0.3, 0.5, 0.2)
        assert (v.avg_quality, v.analyzed, v.sentiments) == (0.75, 2, {"positive": 1, "negative": 1})
        assert v.topics == (("izin", 2), ("bordro", 1))
        assert [(c.item, c.met, c.failed, c.not_applicable) for c in v.checks] == [("Ad?", 1, 1, 0), ("Yasak?", 0, 0, 1)]
        assert len(v.daily) == 1 and (v.daily[0].calls, v.daily[0].errored, v.daily[0].left) == (2, 1, 0)
        f = v.funnel
        assert (f.started, f.user_spoke, f.answered, f.clean, f.positive) == (2, 2, 2, 1, 0)
        assert v.latency_pct["stt"] == (200, 300) and v.latency_pct["total"][0] == 1200
        assert [(w.positive, w.negative) for w in v.weekly] == [(1, 1)] or sum(w.positive for w in v.weekly) == 1
        failed = await insights.stats(a, today, today, TZ, "destek", "Ad?", "not_met")
        assert failed.calls == 1 and failed.funnel.positive == 0
        rows, total = await insights.list(a, CallFilter(today, today, check_item="Ad?", check_result="met"), TZ)
        assert total == 1 and rows[0].id == first
        assert (await insights.list(a, CallFilter(today, today, check_item="Yok", check_result="met"), TZ))[1] == 0
        other = await insights.stats(a, today, today, TZ, "satis")
        assert other.errors_by_stage == {"other": 1} and other.talk_user_pct is None
        assert len((await insights.stats(a, today.replace(day=1), today, TZ)).daily) == today.day
        assert uuid.UUID(str(first))
    finally:
        async with tenant_session(sessions, a) as s:
            await s.execute(text("DELETE FROM voice_calls WHERE actor = 'u-4'"))


async def test_funnel_is_nested_for_calls_without_turns(app_engine, tenants):
    """S6b öncesi görüşme (tur ve konuşma süresi yok) asistan cevap verdiyse kullanıcı konuşmuş sayılır: huni iç içe."""

    from modules.platform.adapters.pg_audit import PgAuditLog
    from modules.voice.adapters.pg_call_insights import PgCallInsights
    a = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    log = PgCallLog(sessions)
    try:
        await log.record(a, "u-5", CallSummary("huni", 9.0, 2, (None, None), (None, None), (None, None), "silence", ()))
        await log.record(a, "u-5", CallSummary("huni", 3.0, 0, (None, None), (None, None), (None, None), "silence", ()))
        f = (await PgCallInsights(sessions, PgAuditLog).stats(a, _today(), _today(), TZ, "huni")).funnel
        assert (f.started, f.user_spoke, f.answered) == (2, 1, 1)
    finally:
        async with tenant_session(sessions, a) as s:
            await s.execute(text("DELETE FROM voice_calls WHERE actor = 'u-5'"))


async def test_stage_totals_are_stored_shown_and_averaged(app_engine, tenants):
    """Aşama toplamları (göç 0093): görüşme detayında o görüşmenin toplamı, özette görüşme başına ortalama; toplamı
    olmayan eski görüşme ortalamaya girmez."""

    from modules.platform.adapters.pg_audit import PgAuditLog
    from modules.voice.adapters.pg_call_insights import PgCallInsights
    a = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    log, insights = PgCallLog(sessions), PgCallInsights(sessions, PgAuditLog)
    base = CallSummary("toplam", 9.0, 2, (300, 400), (900, 1000), (600, 700), "silence", ())
    try:
        first = await log.record(a, "u-6", CallSummary(**{**base.__dict__, "totals": (600, 1800, 1200),
                                                           "latency_parts": {"endpointing_wait": 300, "pipeline": 40}}))
        await log.record(a, "u-6", CallSummary(**{**base.__dict__, "totals": (1000, 2200, None)}))
        d = await insights.get(a, first, "denetci")
        assert d is not None and d.totals == (600, 1800, 1200)
        assert d.latency_parts == {"endpointing_wait": 300, "pipeline": 40}          # bekleme kırılımı (göç 0095)
        old = await log.record(a, "u-6", base)
        assert (await insights.get(a, old, "denetci")).latency_parts is None
        v = await insights.stats(a, _today(), _today(), TZ, "toplam")
        assert v.avg_totals == {"stt": 800, "llm": 2000, "tts": 1200}
    finally:
        async with tenant_session(sessions, a) as s:
            await s.execute(text("DELETE FROM voice_calls WHERE actor = 'u-6'"))
