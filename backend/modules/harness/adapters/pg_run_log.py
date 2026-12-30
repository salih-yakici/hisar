"""RunLog'un Postgres uygulaması (ADR-031; göç 0055 `runs`): tenant_session (RLS) + açık tenant_id (ANAYASA §7.1).

Portal / gömme / değerlendirme / önizleme koşusu tek satır olarak eklenir. Çalıştırma API'sinin ilk çalıştırmasının
özeti o koşunun satırına yazılır; onaydan sonraki devam alt satırdır (`parent_id`). İçerik yazılmaz.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import affected, tenant_session
from modules.harness.domain.run_record import RunRecord
from modules.harness.domain.run_timeline import fit_timeline

_SUMMARY = ("started_at = :started, duration_ms = :ms, outcome = :outcome, error_code = coalesce(:code, error_code), "
            "error_category = :category, guard_rule = :rule, tool_calls = CAST(:tools AS jsonb), request_id = :rid, "
            "prompt_tokens = :pt, completion_tokens = :ct, context_tokens = :ctx, history_dropped = :hd, "
            "model_role = :role, turns = :turns, retries = :retries, fallback_used = :fb, finish = :finish, "
            "timeline = CAST(:timeline AS jsonb), assistant_slug = :slug, end_user = :eu, "
            "user_subject = :us, detail_on = :detail")
_INSERT = text("""
    INSERT INTO runs (tenant_id, id, parent_id, status, assistant_slug, channel, started_at, duration_ms, outcome,
                      error_code, error_category, guard_rule, tool_calls, request_id, prompt_tokens, completion_tokens,
                      context_tokens, history_dropped, model_role, turns, retries, fallback_used, finish, timeline,
                      end_user, user_subject, detail_on)
    VALUES (:t, :id, :parent, :status, :slug, :channel, :started, :ms, :outcome, :code, :category, :rule,
            CAST(:tools AS jsonb), :rid, :pt, :ct, :ctx, :hd, :role, :turns, :retries, :fb, :finish,
            CAST(:timeline AS jsonb), :eu, :us, :detail)
    RETURNING id
""")
_ON_API_RUN = text(f"UPDATE runs SET {_SUMMARY} WHERE tenant_id = :t AND id = :parent")


class PgRunLog:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def record(self, tenant_id: UUID, run: RunRecord) -> UUID:
        tools = [{"tool": c.tool[:120], "ok": c.ok, **({"error": c.error} if c.error else {})}
                 for c in run.tool_calls]
        params = {
            "t": tenant_id, "id": uuid.uuid4(), "slug": run.assistant_slug[:80], "channel": run.channel,
            "status": run.status, "started": run.started_at, "ms": run.duration_ms, "outcome": run.outcome,
            "code": run.error_code, "category": run.error_category, "rule": run.guard_rule,
            "tools": json.dumps(tools, ensure_ascii=False), "rid": run.request_id, "pt": run.prompt_tokens,
            "ct": run.completion_tokens, "ctx": run.context_tokens, "hd": run.history_dropped, "role": run.model_role,
            "turns": run.turns, "retries": run.retries, "fb": run.fallback_used, "finish": run.finish,
            "timeline": json.dumps(fit_timeline(run.timeline), ensure_ascii=False),
            "parent": UUID(run.api_run_id) if run.api_run_id else None, "eu": run.end_user,
            "us": run.user_subject, "detail": run.detail_on}
        async with tenant_session(self._sessions, tenant_id) as s:
            # İlk çalıştırma: özet API koşusunun satırına (durumu RunService ayrıca günceller); devam alt satır
            first = run.api_run_id is not None and not run.resumed
            if first and await affected(s, _ON_API_RUN, params):
                return UUID(run.api_run_id)
            return (await s.execute(_INSERT, params)).scalar_one()

    async def month_tokens(self, tenant_id: UUID, subject: str, since: datetime) -> int:
        """Kişinin `since`'ten bu yana harcadığı token (KK aylık bütçe; `runs_user_month` dizini)."""
        async with tenant_session(self._sessions, tenant_id) as s:
            return int((await s.execute(text("""
                SELECT coalesce(sum(prompt_tokens + completion_tokens), 0) FROM runs
                 WHERE tenant_id = :t AND user_subject = :u AND started_at >= :since"""),
                {"t": tenant_id, "u": subject, "since": since})).scalar_one())
