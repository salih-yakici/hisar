"""voice sözleşme sahtesi: `FakeCallInsights` (paket: `tests/contracts/voice/fakes/__init__.py`)."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from tests.contracts.voice.fakes.central_lexicon_store import pg_lower


def _pct(values: list, p: float):
    """`percentile_cont`: doğrusal ara değer; değer yoksa None."""
    v = sorted(x for x in values if x is not None)
    if not v:
        return None
    pos = p * (len(v) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (pos - lo)


def _avg(values: list):
    v = [x for x in values if x is not None]
    return sum(v) / len(v) if v else None


def _round(v, digits: int = 1):
    return None if v is None else round(float(v), digits)


def _int(v):
    return None if v is None else round(float(v))


def _stages(rows) -> dict[str, int]:
    """Aşama → hatalı görüşme sayısı (önek başına ayrı sayılır, bilinmeyen önekler `other`'da toplanır)."""
    out: dict[str, int] = {}
    for stage in {e.split(":", 1)[0] for c in rows for e in c["errors"]}:
        n = sum(any(e.split(":", 1)[0] == stage for e in c["errors"]) for c in rows)
        key = stage if stage in ("stt", "llm", "tts") else "other"
        out[key] = out.get(key, 0) + n
    return out


def _topics(rows) -> dict[str, int]:
    out: dict[str, int] = {}
    for c in rows:
        for t in c["topics"]:
            out[pg_lower(t)] = out.get(pg_lower(t), 0) + 1
    return out


def _rates(rows) -> dict[str, dict[str, int]]:
    """Analizi biten görüşmelerde sonucu olan kontrol maddeleri: madde → sonuç → sayı."""
    out: dict[str, dict[str, int]] = {}
    for c in rows:
        if c["analysis_status"] != "done":
            continue
        for x in c["checklist"] or []:
            if "result" in x:
                out.setdefault(x["item"], {}).setdefault(x["result"], 0)
                out[x["item"]][x["result"]] += 1
    return out


def _daily(rows, start, end, zone) -> list:
    from modules.voice.contract import CallDay
    out, d = [], start
    while d <= end:
        day = [c for c in rows if c["created_at"].astimezone(zone).date() == d]
        out.append(CallDay(d, len(day), sum(bool(c["errors"]) for c in day),
                           sum(not c["errors"] and c["end_reason"] == "client_left" for c in day)))
        d += timedelta(days=1)
    return out


def _weekly(rows, zone) -> dict:
    """Haftanın pazartesisi (kurumun saat diliminde) → tonu olan görüşmelerin sayısı."""
    out: dict = {}
    for c in rows:
        if c["sentiment"] is not None:
            local = c["created_at"].astimezone(zone).date()
            w = out.setdefault(local - timedelta(days=local.weekday()), {"positive": 0, "neutral": 0, "negative": 0})
            if c["sentiment"] in w:
                w[c["sentiment"]] += 1
    return out


class FakeCallInsights:
    """`CallInsights` + görüşme kaydının yazma yüzü (`PgCallLog.record` / `save_analysis`, testin tohumu): kurum
    ayrımı (RLS gibi), günler kurumun saat diliminde, liste en yeni önce; ayrıntıyı okuma `voice.call_viewed`
    denetimine yazılır (`audit`: kurum, eylem, kayıt, ayrıntı). `filters` / `timezones` portal testleri için."""

    def __init__(self) -> None:
        self.calls: dict[UUID, dict] = {}
        self.audit: list[tuple[UUID, str, str, dict]] = []
        self.filters: list = []
        self.timezones: list[str] = []

    # yazma yüzü (tohum)
    async def record(self, tenant_id, actor, call, call_id=None, status="none", key_sealed=None, job=None):
        call_id = call_id or uuid4()
        self.calls[call_id] = {
            "tenant": tenant_id, "id": call_id, "assistant": call.assistant, "actor": actor,
            "created_at": datetime.now(UTC), "duration_s": call.duration_s, "turns": call.turns,
            "stt": call.stt, "llm": call.llm, "tts": call.tts, "end_reason": call.end_reason,
            "errors": tuple(call.errors), "user_talk_s": call.user_talk_s, "bot_talk_s": call.bot_talk_s,
            "interruptions": call.interruptions, "latency": call.latency,
            "checklist": [{"item": c} for c in call.checklist] or None, "analysis_status": status,
            "summary": None, "sentiment": None, "topics": (), "reason": None, "quality_score": None,
            "analysis_error": None, "purged": False, "totals": tuple(call.totals),
            "latency_parts": dict(call.latency_parts) if call.latency_parts else None,
            "transcript": tuple(call.transcript), "outcome_schema": call.outcome_schema,
            "assistant_version": call.assistant_version, "outcome": None, "channel": call.channel}
        return call_id

    async def save_analysis(self, tenant_id, call_id, analysis, outcome=None):
        c = self.calls.get(call_id)
        if c is None or c["tenant"] != tenant_id or c["analysis_status"] != "pending":
            return
        if outcome is not None:                      # görüşme sonucu (ADR-100): görüşmenin anlık görüntüsüyle
            c["outcome"] = (outcome, datetime.now(UTC))
        c.update(analysis_status="done", analysis_error=None, summary=analysis.summary,
                 sentiment=analysis.sentiment, topics=tuple(analysis.topics), reason=analysis.reason,
                 checklist=[x.to_dict() for x in analysis.checks] or None, quality_score=analysis.score)

    # okuma yüzü
    @staticmethod
    def _row(c):
        from modules.voice.contract import CallRow
        return CallRow(c["id"], c["assistant"], c["actor"], c["created_at"], c["duration_s"], c["turns"],
                       c["end_reason"], c["errors"], c["interruptions"], c["latency"][0], c["analysis_status"],
                       c["sentiment"], c["quality_score"], c["channel"])

    def _base(self, tenant_id, start, end, tz, assistant=None, check_item=None, check_result=None):
        zone = ZoneInfo(tz)

        def checked(c):
            if not check_item:
                return True
            want = {"item": check_item, **({"result": check_result} if check_result else {})}
            return any(isinstance(x, dict) and want.items() <= x.items() for x in c["checklist"] or [])
        return [c for c in self.calls.values()
                if c["tenant"] == tenant_id and start <= c["created_at"].astimezone(zone).date() <= end
                and (not assistant or c["assistant"] == assistant) and checked(c)]

    @staticmethod
    def _stored(c):
        from modules.voice.contract import StoredOutcome
        if c["outcome"] is None:
            return None
        o, at = c["outcome"]
        return StoredOutcome(c["id"], c["assistant"], c["assistant_version"], o.schema_name, at, dict(o.values),
                             {k: dict(v) for k, v in o.statuses.items()}, dict(o.turns))

    async def outcome_schemas(self, tenant_id, assistant, start, end, timezone, viewer):
        from modules.studio.contract import OutcomeSchema
        self.audit.append((tenant_id, "voice.call_outcomes_exported", assistant,
                           {"by": viewer, "assistant": assistant, "start": start.isoformat(), "end": end.isoformat()}))
        rows = [c for c in self._base(tenant_id, start, end, timezone, assistant) if c["outcome_schema"]]
        rows.sort(key=lambda c: c["created_at"], reverse=True)
        rows.sort(key=lambda c: (c["assistant_version"] is not None, c["assistant_version"] or 0), reverse=True)
        seen, out = set(), []
        for c in rows:                                # sürüm başına en yeni anlık görüntü
            if c["assistant_version"] not in seen:
                seen.add(c["assistant_version"])
                out.append(OutcomeSchema.from_dict(c["outcome_schema"]))
        return out

    async def outcome_rows(self, tenant_id, assistant, start, end, timezone, after, limit):
        rows = [c for c in self._base(tenant_id, start, end, timezone, assistant) if c["outcome"] is not None]
        rows.sort(key=lambda c: (c["created_at"], c["id"]))
        if after is not None:
            rows = [c for c in rows if (c["created_at"], c["id"]) > after]
        from modules.voice.contract import ExportedOutcome
        return [ExportedOutcome(c["created_at"], self._stored(c)) for c in rows[:limit]]

    async def list(self, tenant_id, f, timezone):
        self.filters.append(f)
        self.timezones.append(timezone)
        rows = [c for c in self._base(tenant_id, f.start, f.end, timezone, f.assistant, f.check_item, f.check_result)
                if (not f.end_reason or c["end_reason"] == f.end_reason)
                and (not f.sentiment or c["sentiment"] == f.sentiment) and (not f.errors_only or c["errors"])]
        rows.sort(key=lambda c: c["created_at"], reverse=True)
        return [self._row(c) for c in rows[f.offset:f.offset + f.limit]], len(rows)

    async def get(self, tenant_id, call_id, viewer):
        from modules.voice.contract import CallDetail, CallTurnView
        c = self.calls.get(call_id)
        if c is None or c["tenant"] != tenant_id:
            return None
        self.audit.append((tenant_id, "voice.call_viewed", str(call_id), {"by": viewer}))
        turns = () if c["purged"] else tuple(CallTurnView(i, t.role, t.text, t.at_ms, t.interrupted)
                                             for i, t in enumerate(c["transcript"]))
        return CallDetail(self._row(c), c["stt"], c["llm"], c["tts"], c["user_talk_s"], c["bot_talk_s"],
                          c["latency"][1], c["summary"], c["topics"], c["reason"],
                          tuple(x for x in (c["checklist"] or []) if isinstance(x, dict)), c["analysis_error"],
                          c["purged"], turns, c["totals"], c["latency_parts"], self._stored(c))

    async def stats(self, tenant_id, start, end, timezone, assistant=None, check_item=None, check_result=None):
        from modules.voice.contract import CallCheckRate, CallFunnel, CallStatsView, CallWeek
        self.filters.append(("stats", check_item, check_result))
        self.timezones.append(timezone)
        rows, zone = self._base(tenant_id, start, end, timezone, assistant, check_item, check_result), \
            ZoneInfo(timezone)
        talked = [c for c in rows if c["user_talk_s"] is not None and c["duration_s"] > 0]
        duration = sum(c["duration_s"] for c in talked)

        def share(key):
            parts = [c[key] for c in talked if c[key] is not None]
            return _round(sum(parts) / duration, 3) if parts and duration else None
        user_pct, bot_pct = share("user_talk_s"), share("bot_talk_s")
        by_stage, topics, rates = _stages(rows), _topics(rows), _rates(rows)
        daily, weeks = _daily(rows, start, end, zone), _weekly(rows, zone)

        def counts(key):
            out: dict = {}
            for c in rows:
                if c[key] is not None:
                    out[c[key]] = out.get(c[key], 0) + 1
            return out
        spoke = [c for c in rows if c["turns"] > 0 or (c["user_talk_s"] or 0) > 0
                 or any(t.role == "user" for t in c["transcript"])]
        answered = [c for c in rows if c["turns"] > 0]
        clean = [c for c in answered if not c["errors"]]

        def avg(key, i):
            return _avg([c[key][i] for c in rows])
        return CallStatsView(
            calls=len(rows), avg_duration_s=_round(_avg([c["duration_s"] for c in rows])),
            avg_turns=_round(_avg([c["turns"] for c in rows])),
            error_rate=_round(_avg([int(bool(c["errors"])) for c in rows]), 3), errors_by_stage=by_stage,
            avg_stt_ms=_int(avg("stt", 0)), avg_llm_ms=_int(avg("llm", 0)), avg_tts_ms=_int(avg("tts", 0)),
            avg_latency_ms=_int(avg("latency", 0)),
            avg_interruptions=_round(_avg([c["interruptions"] for c in rows])), talk_user_pct=user_pct,
            talk_bot_pct=bot_pct,
            silence_pct=None if user_pct is None or bot_pct is None else round(max(0.0, 1 - user_pct - bot_pct), 3),
            avg_quality=_round(_avg([c["quality_score"] for c in rows]), 3),
            analyzed=sum(c["analysis_status"] == "done" for c in rows),
            end_reasons=counts("end_reason"), sentiments=counts("sentiment"),
            topics=tuple(sorted(topics.items(), key=lambda kv: (-kv[1], kv[0]))[:10]),
            checks=tuple(CallCheckRate(item, v.get("met", 0), v.get("not_met", 0), v.get("not_applicable", 0))
                         for item, v in sorted(rates.items())),
            daily=tuple(daily),
            funnel=CallFunnel(len(rows), len(spoke), len(answered), len(clean),
                              sum(c["sentiment"] == "positive" for c in clean)),
            latency_pct={k: (_int(_pct([c[k][0] for c in rows], 0.5)), _int(_pct([c[k][1] for c in rows], 0.95)))
                         for k in ("stt", "llm", "tts")}
            | {"total": (_int(_pct([c["latency"][0] for c in rows], 0.5)),
                         _int(_pct([c["latency"][1] for c in rows], 0.95)))},
            weekly=tuple(CallWeek(w, v["positive"], v["neutral"], v["negative"]) for w, v in sorted(weeks.items())),
            avg_totals={k: _int(_avg([c["totals"][i] for c in rows])) for i, k in enumerate(("stt", "llm", "tts"))})
