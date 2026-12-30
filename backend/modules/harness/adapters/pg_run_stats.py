"""Asistan koşu özetleri (ADR-031; göç 0055 `runs`, harness tablosu): yalnızca okuma; RLS + açık tenant_id (ANAYASA
§7.1). Özeti yazılmış koşular (`outcome` dolu; çalıştırma API'sinin henüz koşmamış kaydı değil). Değerlendirme ve
önizleme koşuları (channel = 'eval' / 'preview') sağlık ölçülerine girmez."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from modules.harness.contract import RunDetail, RunDetailState
from modules.harness.domain.run_detail import missing_state

_RANGE = ("tenant_id = :t AND outcome IS NOT NULL AND channel NOT IN ('eval', 'preview') AND started_at >= :s"
          " AND started_at < :e"
          " AND (CAST(:a AS text) IS NULL OR assistant_slug = :a)")


_RUN_COLS = ("id, assistant_slug, channel, started_at, duration_ms, outcome, error_code, error_category, guard_rule, "
             "request_id, prompt_tokens, completion_tokens, model_role, turns, retries, fallback_used, finish, "
             "tool_calls")


class PgAssistantRunRepository:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    def _p(self, start: date, end: date, slug: str | None = None, *, timezone: str, **extra: object) -> dict[str, Any]:
        """Gün = kurumun günü (`timezone`, IANA; BK D3): aralık sınırı ve günlük gruplama aynı dilimde. Sınırlar saat
        dilimli zaman olarak gider: düz `date` verilirse sürücü onu sürecin yerel saat dilimine göre çevirir ve aralık
        makineye göre kayar."""
        zone = ZoneInfo(timezone)
        return {"t": self._t, "s": datetime.combine(start, time.min, zone),
                "e": datetime.combine(end + timedelta(days=1), time.min, zone), "a": slug, **extra}

    async def per_assistant(self, start: date, end: date, slug: str | None = None, *,
                            timezone: str) -> list[dict[str, Any]]:
        rows = await self._s.execute(text(f"""
            SELECT assistant_slug, count(*) AS runs,
                   count(*) FILTER (WHERE outcome = 'answered') AS answered,
                   count(*) FILTER (WHERE outcome = 'not_found') AS not_found,
                   count(*) FILTER (WHERE outcome = 'error') AS errors,
                   round(avg(duration_ms))::int AS avg_ms,
                   round(percentile_cont(0.95) WITHIN GROUP (ORDER BY duration_ms))::int AS p95_ms,
                   round(avg(context_tokens) FILTER (WHERE context_tokens > 0))::int AS avg_context_tokens,
                   count(*) FILTER (WHERE history_dropped > 0) AS windowed
              FROM runs WHERE {_RANGE}
             GROUP BY assistant_slug ORDER BY runs DESC"""), self._p(start, end, slug, timezone=timezone))
        return [dict(m) for m in rows.mappings()]

    async def daily(self, start: date, end: date, slug: str | None = None, *,
                    timezone: str) -> list[dict[str, Any]]:
        """Asistan × gün (Analitik ısı haritası, ADR-038 eki): çağrı, hata, bulamadım, p95."""
        rows = await self._s.execute(text(f"""
            SELECT assistant_slug, (started_at AT TIME ZONE :tz)::date AS day, count(*) AS runs,
                   count(*) FILTER (WHERE outcome = 'error') AS errors,
                   count(*) FILTER (WHERE outcome = 'not_found') AS not_found,
                   round(percentile_cont(0.95) WITHIN GROUP (ORDER BY duration_ms))::int AS p95_ms
              FROM runs WHERE {_RANGE}
             GROUP BY 1, 2 ORDER BY 1, 2"""), {**self._p(start, end, slug, timezone=timezone), "tz": timezone})
        return [dict(m) for m in rows.mappings()]

    async def activity(self, start: date, end: date, timezone: str, slug: str | None = None) -> list[dict[str, Any]]:
        """Haftanın günü × saat (Analitik yoğunluk haritası): dow 1 (Pzt) – 7 (Paz), hour 0–23, kurumun saat
        diliminde (DZ3 A5); aralık da kurumun günleri (BK D3)."""
        rows = await self._s.execute(text(f"""
            SELECT extract(isodow FROM started_at AT TIME ZONE :tz)::int AS dow,
                   extract(hour FROM started_at AT TIME ZONE :tz)::int AS hour, count(*) AS runs
              FROM runs WHERE {_RANGE} GROUP BY 1, 2 ORDER BY 1, 2"""),
            {**self._p(start, end, slug, timezone=timezone), "tz": timezone})
        return [dict(m) for m in rows.mappings()]

    async def channels_daily(self, start: date, end: date, slug: str | None = None, *,
                             timezone: str) -> list[dict[str, Any]]:
        """Gün × kanal (portal, api, task, voice, embed …): Analitik "kullanım nereden geliyor"."""
        rows = await self._s.execute(text(f"""
            SELECT (started_at AT TIME ZONE :tz)::date AS day, channel, count(*) AS runs
              FROM runs WHERE {_RANGE} GROUP BY 1, 2 ORDER BY 1, 2"""),
            {**self._p(start, end, slug, timezone=timezone), "tz": timezone})
        return [dict(m) for m in rows.mappings()]

    async def errors_by_category(self, start: date, end: date, slug: str | None = None, *,
                                 timezone: str) -> list[dict[str, Any]]:
        rows = await self._s.execute(text(f"""
            SELECT assistant_slug, error_category, count(*) AS n FROM runs
             WHERE {_RANGE} AND outcome = 'error' GROUP BY assistant_slug, error_category"""),
            self._p(start, end, slug, timezone=timezone))
        return [dict(m) for m in rows.mappings()]

    async def guard_blocks(self, start: date, end: date, slug: str | None = None, *,
                           timezone: str) -> list[dict[str, Any]]:
        rows = await self._s.execute(text(f"""
            SELECT coalesce(guard_rule, 'word') AS rule, count(*) AS n FROM runs
             WHERE {_RANGE} AND error_category = 'guard' GROUP BY 1 ORDER BY n DESC"""),
            self._p(start, end, slug, timezone=timezone))
        return [dict(m) for m in rows.mappings()]

    async def reliability(self, start: date, end: date, slug: str | None = None, *,
                          timezone: str) -> list[dict[str, Any]]:
        """DG: ajan katmanının yakalayıp yeniden denediği sorunlar (koşu izindeki `retry` olayları, neden başına)."""
        rows = await self._s.execute(text(f"""
            SELECT e->>'reason' AS reason, count(*) AS n FROM runs, jsonb_array_elements(timeline) e
             WHERE {_RANGE} AND e->>'k' = 'retry' AND e ? 'reason' GROUP BY 1 ORDER BY n DESC"""),
            self._p(start, end, slug, timezone=timezone))
        return [dict(m) for m in rows.mappings()]

    async def connections(self, start: date, end: date, slug: str | None = None, *,
                          timezone: str) -> list[dict[str, Any]]:
        """MCP adımları: bağlantı adı = 'mcp:' ile '/' arası (araç adı ayrılır)."""
        rows = await self._s.execute(text(f"""
            SELECT split_part(substr(c->>'tool', 5), '/', 1) AS connection,
                   count(*) AS calls,
                   count(*) FILTER (WHERE NOT (c->>'ok')::boolean) AS failed,
                   count(*) FILTER (WHERE c->>'error' = 'unreachable') AS unreachable,
                   count(*) FILTER (WHERE c->>'error' = 'tool_error') AS tool_error,
                   count(*) FILTER (WHERE c->>'error' = 'timeout') AS timeout
              FROM runs r, jsonb_array_elements(r.tool_calls) AS c
             WHERE {_RANGE.replace('tenant_id', 'r.tenant_id')} AND c->>'tool' LIKE 'mcp:%'
             GROUP BY 1 ORDER BY calls DESC"""), self._p(start, end, slug, timezone=timezone))
        return [dict(m) for m in rows.mappings()]

    async def recent_errors(self, start: date, end: date, limit: int, slug: str | None = None, *,
                            timezone: str) -> list[dict[str, Any]]:
        rows = await self._s.execute(text(f"""
            SELECT id, started_at, assistant_slug, error_code, error_category, guard_rule, request_id
              FROM runs WHERE {_RANGE} AND outcome = 'error'
             ORDER BY started_at DESC LIMIT :n"""), self._p(start, end, slug, timezone=timezone, n=limit))
        return [dict(m) for m in rows.mappings()]

    async def get_run_detail(self, run_id: UUID, retention_days: int) -> RunDetail | None:
        row = (await self._s.execute(text("""
            SELECT r.channel, r.detail_on, d.steps, d.truncated, d.created_at,
                   now() - (r.started_at + r.duration_ms * interval '1 millisecond') AS age
              FROM runs r LEFT JOIN run_details d ON d.tenant_id = r.tenant_id AND d.run_id = r.id
             WHERE r.tenant_id = :t AND r.id = :id AND r.outcome IS NOT NULL"""),
            {"t": self._t, "id": run_id})).one_or_none()
        if row is None:
            return None
        if row.steps is not None:
            return RunDetail(RunDetailState.WRITTEN, row.steps, row.truncated, row.created_at)
        return RunDetail(missing_state(row.channel, row.age, retention_days, detail_on=row.detail_on), [])

    async def end_users(self, start: date, end: date, limit: int, *,
                        timezone: str) -> list[dict[str, Any]]:
        """Son kullanıcı kırılımı (H20 adım 8d): API koşuları, kimlik başına koşu ve token; en çok kullanan önce."""
        rows = await self._s.execute(text("""
            SELECT end_user, count(*) AS runs, sum(prompt_tokens)::int AS prompt_tokens,
                   sum(completion_tokens)::int AS completion_tokens,
                   count(*) FILTER (WHERE outcome = 'error') AS errors, max(started_at) AS last_at
              FROM runs WHERE tenant_id = :t AND end_user IS NOT NULL AND outcome IS NOT NULL
               AND started_at >= :s AND started_at < :e
             GROUP BY end_user ORDER BY sum(prompt_tokens + completion_tokens) DESC, end_user LIMIT :n"""),
            self._p(start, end, timezone=timezone, n=limit))
        return [dict(m) for m in rows.mappings()]

    async def users(self, start: date, end: date, limit: int, *,
                    timezone: str) -> list[dict[str, Any]]:
        """Portal üyesi kırılımı (KK): kişi başına koşu, token, hata, asistan sayısı; en çok kullanan önce."""
        rows = await self._s.execute(text("""
            SELECT user_subject, count(*) AS runs, sum(prompt_tokens)::int AS prompt_tokens,
                   sum(completion_tokens)::int AS completion_tokens,
                   count(*) FILTER (WHERE outcome = 'error') AS errors,
                   count(DISTINCT assistant_slug) AS assistants, max(started_at) AS last_at
              FROM runs WHERE tenant_id = :t AND user_subject IS NOT NULL AND outcome IS NOT NULL
               AND started_at >= :s AND started_at < :e
             GROUP BY user_subject ORDER BY sum(prompt_tokens + completion_tokens) DESC, user_subject LIMIT :n"""),
            self._p(start, end, timezone=timezone, n=limit))
        return [dict(m) for m in rows.mappings()]

    async def value(self, start: date, end: date, *, timezone: str) -> list[dict[str, Any]]:
        """Değer raporu (KK-C): asistan başına tamamlanan iş (cevaplanan koşu; onaya duran ilk yarı sayılmaz, devamı
        sayılır), görev koşusu ve kullanan kişi. Değerlendirme ve önizleme iş değildir."""
        rows = await self._s.execute(text(f"""
            SELECT assistant_slug,
                   count(*) FILTER (WHERE outcome = 'answered' AND finish IS DISTINCT FROM 'approval') AS done,
                   count(*) FILTER (WHERE channel = 'task') AS task_runs,
                   count(DISTINCT user_subject) AS people
              FROM runs WHERE {_RANGE} GROUP BY assistant_slug"""), self._p(start, end, timezone=timezone))
        return [dict(m) for m in rows.mappings()]

    async def tokens_since(self, since: datetime, subject: str | None = None) -> dict[str, int]:
        """Kişi başına `since`'ten bu yana token (KK bütçe çubuğu; denetimle aynı dönem ve dizin)."""
        rows = await self._s.execute(text("""
            SELECT user_subject, sum(prompt_tokens + completion_tokens)::bigint AS tokens FROM runs
             WHERE tenant_id = :t AND user_subject IS NOT NULL AND started_at >= :since
               AND (CAST(:u AS text) IS NULL OR user_subject = :u)
             GROUP BY user_subject"""), {"t": self._t, "since": since, "u": subject})
        return {r.user_subject: int(r.tokens) for r in rows}

    # --- koşu izi (ADR-050) ---------------------------------------------------------------------------------
    async def list_runs(self, start: date, end: date, slug: str | None, channel: str | None, finish: str | None,
                        limit: int, before: datetime | None = None, *,
                        timezone: str) -> list[dict[str, Any]]:
        """Koşu listesi (değerlendirme ve önizleme dahil; kanal süzgeciyle). İçerik yok."""
        rows = await self._s.execute(text(f"""
            SELECT {_RUN_COLS} FROM runs
             WHERE tenant_id = :t AND outcome IS NOT NULL AND started_at >= :s AND started_at < :e
               AND (CAST(:a AS text) IS NULL OR assistant_slug = :a)
               AND (CAST(:c AS text) IS NULL OR channel = :c)
               AND (CAST(:f AS text) IS NULL OR coalesce(finish, CASE outcome WHEN 'error' THEN 'error'
                                                                ELSE outcome END) = :f)
               AND (CAST(:b AS timestamptz) IS NULL OR started_at < :b)
             ORDER BY started_at DESC LIMIT :n"""),
            self._p(start, end, slug, timezone=timezone, c=channel, f=finish, b=before, n=limit))
        return [dict(m) for m in rows.mappings()]

    async def get_run(self, run_id: UUID) -> dict[str, Any] | None:
        row = (await self._s.execute(text(f"""
            SELECT {_RUN_COLS}, user_subject, timeline, context_tokens, history_dropped,
                   coalesce(parent_id, CASE WHEN key_ref IS NOT NULL THEN id END) AS api_run_id
              FROM runs WHERE tenant_id = :t AND id = :id AND outcome IS NOT NULL"""),
            {"t": self._t, "id": run_id})).mappings().first()
        if row is None:
            return None
        actions = [UUID(e["action_id"]) for e in row["timeline"] if e["k"] == "approval"]
        # Dört gözde onaylayan ikinci kişidir; ret hep isteği açanındır
        decided = (await self._s.execute(text("""
            SELECT id, CASE WHEN status = 'rejected' THEN user_subject ELSE coalesce(second_by, user_subject) END AS by
              FROM mcp_pending_actions WHERE tenant_id = :t AND id = ANY(:ids)"""),
            {"t": self._t, "ids": actions})).mappings()
        return {**row, "approvers": {str(d["id"]): d["by"] for d in decided}}
