"""Sesli görüşme analitiğinin Postgres uygulaması (göç 0091, 0092; SES S6b): liste, ayrıntı (turlar; okuma denetim
kaydıyla aynı transaction'da), özet. RLS + açık tenant_id; günler kurumun saat diliminde (`:tz`, DZ3 A5)."""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from typing import Any, SupportsFloat
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.json_values import as_object, is_object
from modules.platform.contract import AuditLogFor
from modules.studio.contract import OutcomeSchema
from modules.voice.contract import (
    CallChannel,
    CallCheckRate,
    CallDay,
    CallDetail,
    CallFilter,
    CallFunnel,
    CallRow,
    CallStatsView,
    CallTurnView,
    CallWeek,
    CheckResult,
    ExportedOutcome,
    OutcomePosition,
    Sentiment,
    StoredOutcome,
)

_DAY = "(created_at AT TIME ZONE :tz)::date"
_ROW = """id, assistant, actor, created_at, duration_s, turns, end_reason, errors, interruptions, latency_avg_ms,
          analysis_status, sentiment, quality_score, channel"""
STAGES = ("stt", "llm", "tts")


def _check(item: str | None, result: str | None) -> str | None:
    """Kontrol maddesi süzgeci: jsonb içerme (`[{item, result}]`); madde yoksa süzmez."""
    if not item:
        return None
    return json.dumps([{"item": item, **({"result": result} if result else {})}], ensure_ascii=False)


def _where(f_assistant: str | None, end_reason: str | None = None, sentiment: str | None = None,
           *, errors_only: bool = False, check: str | None = None) -> str:
    parts = ["tenant_id = :t", f"{_DAY} BETWEEN :s AND :e"]
    if check:
        parts.append("checklist @> CAST(:chk AS jsonb)")
    if f_assistant:
        parts.append("assistant = :a")
    if end_reason:
        parts.append("end_reason = :reason")
    if sentiment:
        parts.append("sentiment = :sentiment")
    if errors_only:
        parts.append("cardinality(errors) > 0")
    return " AND ".join(parts)


def _outcome(raw: object) -> StoredOutcome | None:
    """`row_to_json` belgesi → sonuç (detay; göç 0114). Yoksa None. Biçim göçün sütunları; tipler burada daraltılır."""
    if not is_object(raw):
        return None
    version, turns = raw.get("assistant_version"), as_object(raw.get("turns"))
    return StoredOutcome(
        UUID(str(raw["call_id"])), str(raw["assistant"]), version if isinstance(version, int) else None,
        str(raw["schema_name"]), datetime.fromisoformat(str(raw["created_at"])), as_object(raw.get("values")),
        {k: {sk: str(sv) for sk, sv in as_object(v).items()} for k, v in as_object(raw.get("statuses")).items()},
        {k: v if isinstance(v, int) else None for k, v in turns.items()})


def _row(r: Row[Any]) -> CallRow:
    return CallRow(r.id, r.assistant, r.actor, r.created_at, r.duration_s, r.turns, r.end_reason, tuple(r.errors),
                   r.interruptions, r.latency_avg_ms, r.analysis_status, r.sentiment, r.quality_score,
                   CallChannel(r.channel))


def _round(v: SupportsFloat | None, digits: int = 1) -> float | None:
    return None if v is None else round(float(v), digits)


def _int(v: SupportsFloat | None) -> int | None:
    return None if v is None else round(float(v))


class PgCallInsights:
    def __init__(self, sessions: async_sessionmaker[AsyncSession], audit: AuditLogFor) -> None:
        self._sessions, self._audit = sessions, audit

    async def list(self, tenant_id: UUID, f: CallFilter, timezone: str) -> tuple[list[CallRow], int]:
        chk = _check(f.check_item, f.check_result)
        params = {"t": tenant_id, "tz": timezone, "s": f.start, "e": f.end, "a": f.assistant, "reason": f.end_reason,
                  "sentiment": f.sentiment, "limit": f.limit, "offset": f.offset, "chk": chk}
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = (await s.execute(text(f"""
                SELECT {_ROW}, count(*) OVER () AS total FROM voice_calls
                 WHERE {_where(f.assistant, f.end_reason, f.sentiment, errors_only=f.errors_only, check=chk)}
                 ORDER BY created_at DESC LIMIT :limit OFFSET :offset"""), params)).all()
            total = rows[0].total if rows else (await s.execute(text(f"""
                SELECT count(*) FROM voice_calls
                 WHERE {_where(f.assistant, f.end_reason, f.sentiment, errors_only=f.errors_only, check=chk)}"""),
                params)).scalar_one()
        return [_row(r) for r in rows], total

    async def get(self, tenant_id: UUID, call_id: UUID, viewer: str) -> CallDetail | None:
        async with tenant_session(self._sessions, tenant_id) as s:
            r = (await s.execute(text(f"""
                SELECT {_ROW}, stt_avg_ms, stt_max_ms, llm_avg_ms, llm_max_ms, tts_avg_ms, tts_max_ms, user_talk_s,
                       bot_talk_s, latency_p95_ms, summary, topics, reason, checklist, analysis_error,
                       transcript_purged_at IS NOT NULL AS purged, stt_total_ms, llm_total_ms, tts_total_ms,
                       latency_parts,
                       (SELECT row_to_json(o) FROM voice_call_outcomes o
                         WHERE o.tenant_id = voice_calls.tenant_id AND o.call_id = voice_calls.id) AS outcome
                  FROM voice_calls WHERE tenant_id = :t AND id = :c"""), {"t": tenant_id, "c": call_id})).one_or_none()
            if r is None:
                return None
            turns = (await s.execute(text("""
                SELECT seq, role, text, at_ms, interrupted FROM voice_call_turns
                 WHERE tenant_id = :t AND call_id = :c ORDER BY seq"""), {"t": tenant_id, "c": call_id})).all()
            await self._audit(s, tenant_id).append("voice.call_viewed", str(call_id), actor_type="user",
                                                   detail={"by": viewer})
        return CallDetail(_row(r), (r.stt_avg_ms, r.stt_max_ms), (r.llm_avg_ms, r.llm_max_ms),
                          (r.tts_avg_ms, r.tts_max_ms), r.user_talk_s, r.bot_talk_s, r.latency_p95_ms, r.summary,
                          tuple(r.topics), r.reason, tuple(c for c in (r.checklist or ()) if is_object(c)),
                          r.analysis_error, r.purged, tuple(CallTurnView(*t) for t in turns),
                          (r.stt_total_ms, r.llm_total_ms, r.tts_total_ms), r.latency_parts, _outcome(r.outcome))

    async def stats(self, tenant_id: UUID, start: date, end: date, timezone: str, assistant: str | None = None,
                    check_item: str | None = None, check_result: str | None = None) -> CallStatsView:
        chk = _check(check_item, check_result)
        params = {"t": tenant_id, "tz": timezone, "s": start, "e": end, "a": assistant, "chk": chk}
        base = f"FROM voice_calls WHERE {_where(assistant, check=chk)}"
        # Huni iç içe: asistan cevap verdiyse kullanıcı konuşmuştur (S6b öncesi görüşmelerde tur ve süre yok)
        spoke = ("(turns > 0 OR user_talk_s > 0 OR EXISTS (SELECT 1 FROM voice_call_turns t"
                 " WHERE t.tenant_id = voice_calls.tenant_id AND t.call_id = voice_calls.id AND t.role = 'user'))")
        talked = "user_talk_s IS NOT NULL AND duration_s > 0"
        async with tenant_session(self._sessions, tenant_id) as s:
            m = (await s.execute(text(f"""
                SELECT count(*) AS calls, avg(duration_s) AS duration, avg(turns) AS turns,
                       avg((cardinality(errors) > 0)::int) AS error_rate, avg(stt_avg_ms) AS stt,
                       avg(llm_avg_ms) AS llm, avg(tts_avg_ms) AS tts, avg(latency_avg_ms) AS latency,
                       avg(interruptions) AS interruptions,
                       sum(user_talk_s) FILTER (WHERE {talked}) / nullif(sum(duration_s) FILTER (WHERE {talked}), 0)
                           AS user_pct,
                       sum(bot_talk_s) FILTER (WHERE {talked}) / nullif(sum(duration_s) FILTER (WHERE {talked}), 0)
                           AS bot_pct,
                       avg(quality_score) AS quality, count(*) FILTER (WHERE analysis_status = 'done') AS analyzed,
                       count(*) FILTER (WHERE {spoke}) AS spoke, count(*) FILTER (WHERE turns > 0) AS answered,
                       count(*) FILTER (WHERE turns > 0 AND cardinality(errors) = 0) AS clean,
                       count(*) FILTER (WHERE turns > 0 AND cardinality(errors) = 0
                                          AND sentiment = '{Sentiment.POSITIVE}') AS positive,
                       percentile_cont(0.5) WITHIN GROUP (ORDER BY stt_avg_ms) AS stt50,
                       percentile_cont(0.95) WITHIN GROUP (ORDER BY stt_max_ms) AS stt95,
                       percentile_cont(0.5) WITHIN GROUP (ORDER BY llm_avg_ms) AS llm50,
                       percentile_cont(0.95) WITHIN GROUP (ORDER BY llm_max_ms) AS llm95,
                       percentile_cont(0.5) WITHIN GROUP (ORDER BY tts_avg_ms) AS tts50,
                       percentile_cont(0.95) WITHIN GROUP (ORDER BY tts_max_ms) AS tts95,
                       percentile_cont(0.5) WITHIN GROUP (ORDER BY latency_avg_ms) AS lat50,
                       percentile_cont(0.95) WITHIN GROUP (ORDER BY latency_p95_ms) AS lat95,
                       avg(stt_total_ms) AS stt_tot, avg(llm_total_ms) AS llm_tot, avg(tts_total_ms) AS tts_tot
                {base}"""), params)).one()
            stages = (await s.execute(text(f"""
                SELECT split_part(e, ':', 1) AS stage, count(DISTINCT id) AS n
                  FROM (SELECT id, unnest(errors) AS e {base}) x GROUP BY 1"""), params)).all()
            reasons = (await s.execute(text(f"SELECT end_reason, count(*) {base} GROUP BY 1"), params)).all()
            moods = (await s.execute(text(f"SELECT sentiment, count(*) {base} AND sentiment IS NOT NULL GROUP BY 1"),
                                     params)).all()
            topics = (await s.execute(text(f"""
                SELECT lower(topic) AS topic, count(*) AS n
                  FROM (SELECT unnest(topics) AS topic {base}) x GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT 10"""),
                params)).all()
            checks = (await s.execute(text(f"""
                SELECT c->>'item' AS item, c->>'result' AS result, count(*) AS n
                  FROM (SELECT jsonb_array_elements(checklist) AS c {base} AND analysis_status = 'done'
                          AND checklist IS NOT NULL) x
                 WHERE c ? 'result' GROUP BY 1, 2"""), params)).all()
            days = {r.day: r for r in (await s.execute(text(f"""
                SELECT {_DAY} AS day, count(*) AS calls, count(*) FILTER (WHERE cardinality(errors) > 0) AS errored,
                       count(*) FILTER (WHERE cardinality(errors) = 0 AND end_reason = 'client_left') AS left_
                {base} GROUP BY 1"""), params)).all()}
            weeks = (await s.execute(text(f"""
                SELECT date_trunc('week', created_at AT TIME ZONE :tz)::date AS week,
                       count(*) FILTER (WHERE sentiment = '{Sentiment.POSITIVE}') AS positive,
                       count(*) FILTER (WHERE sentiment = '{Sentiment.NEUTRAL}') AS neutral,
                       count(*) FILTER (WHERE sentiment = '{Sentiment.NEGATIVE}') AS negative
                {base} AND sentiment IS NOT NULL GROUP BY 1 ORDER BY 1"""), params)).all()
        by_stage: dict[str, int] = {}
        for r in stages:
            key = r.stage if r.stage in STAGES else "other"
            by_stage[key] = by_stage.get(key, 0) + r.n
        rates: dict[str, dict[str, int]] = {}
        for r in checks:
            rates.setdefault(r.item, {})[r.result] = r.n
        user_pct, bot_pct = _round(m.user_pct, 3), _round(m.bot_pct, 3)
        silence = None if user_pct is None or bot_pct is None else round(max(0.0, 1 - user_pct - bot_pct), 3)
        daily: list[CallDay] = []
        d = start
        while d <= end:
            r = days.get(d)
            daily.append(CallDay(d, r.calls if r else 0, r.errored if r else 0, r.left_ if r else 0))
            d += timedelta(days=1)
        return CallStatsView(
            calls=m.calls, avg_duration_s=_round(m.duration), avg_turns=_round(m.turns),
            error_rate=_round(m.error_rate, 3), errors_by_stage=by_stage, avg_stt_ms=_int(m.stt),
            avg_llm_ms=_int(m.llm), avg_tts_ms=_int(m.tts), avg_latency_ms=_int(m.latency),
            avg_interruptions=_round(m.interruptions), talk_user_pct=user_pct, talk_bot_pct=bot_pct,
            silence_pct=silence, avg_quality=_round(m.quality, 3), analyzed=m.analyzed,
            end_reasons={r[0]: r[1] for r in reasons}, sentiments={r[0]: r[1] for r in moods},
            topics=tuple((r.topic, r.n) for r in topics),
            checks=tuple(CallCheckRate(item, v.get(CheckResult.MET, 0), v.get(CheckResult.NOT_MET, 0),
                                       v.get(CheckResult.NOT_APPLICABLE, 0))
                         for item, v in sorted(rates.items())),
            daily=tuple(daily),
            funnel=CallFunnel(m.calls, m.spoke, m.answered, m.clean, m.positive),
            latency_pct={"stt": (_int(m.stt50), _int(m.stt95)), "llm": (_int(m.llm50), _int(m.llm95)),
                         "tts": (_int(m.tts50), _int(m.tts95)), "total": (_int(m.lat50), _int(m.lat95))},
            weekly=tuple(CallWeek(w.week, w.positive, w.neutral, w.negative) for w in weeks),
            avg_totals={"stt": _int(m.stt_tot), "llm": _int(m.llm_tot), "tts": _int(m.tts_tot)})

    async def outcome_schemas(self, tenant_id: UUID, assistant: str, start: date, end: date, timezone: str,
                              viewer: str) -> list[OutcomeSchema]:
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = (await s.execute(text(f"""
                SELECT DISTINCT ON (assistant_version) outcome_schema FROM voice_calls
                 WHERE tenant_id = :t AND assistant = :a AND outcome_schema IS NOT NULL
                   AND {_DAY} BETWEEN :s AND :e
                 ORDER BY assistant_version DESC NULLS LAST, created_at DESC"""),
                {"t": tenant_id, "a": assistant, "tz": timezone, "s": start, "e": end})).scalars().all()
            await self._audit(s, tenant_id).append(
                "voice.call_outcomes_exported", assistant, actor_type="user",
                detail={"by": viewer, "assistant": assistant, "start": start.isoformat(), "end": end.isoformat()})
        return [OutcomeSchema.from_dict(r) for r in rows if is_object(r)]

    async def outcome_rows(self, tenant_id: UUID, assistant: str, start: date, end: date, timezone: str,
                           after: OutcomePosition | None, limit: int) -> list[ExportedOutcome]:
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = (await s.execute(text("""
                SELECT o.call_id, o.assistant, o.assistant_version, o.schema_name, o.created_at, o."values",
                       o.statuses, o.turns, c.created_at AS call_at
                  FROM voice_call_outcomes o
                  JOIN voice_calls c ON c.tenant_id = o.tenant_id AND c.id = o.call_id
                 WHERE o.tenant_id = :t AND c.assistant = :a
                   AND (c.created_at AT TIME ZONE :tz)::date BETWEEN :s AND :e
                   AND (CAST(:at AS timestamptz) IS NULL OR (c.created_at, c.id) > (:at, CAST(:cid AS uuid)))
                 ORDER BY c.created_at, c.id LIMIT :n"""),
                {"t": tenant_id, "a": assistant, "tz": timezone, "s": start, "e": end,
                 "at": after[0] if after else None, "cid": after[1] if after else None, "n": limit})).all()
        return [ExportedOutcome(r.call_at, StoredOutcome(r.call_id, r.assistant, r.assistant_version, r.schema_name,
                                                         r.created_at, dict(r.values), dict(r.statuses), dict(r.turns)))
                for r in rows]
