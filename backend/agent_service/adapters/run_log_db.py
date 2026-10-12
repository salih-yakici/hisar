"""RunLog'un Postgres uygulaması (ADR-031): tenant_session (RLS) + açık tenant_id (ANAYASA §7.1)."""
from __future__ import annotations

import json
import uuid
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from agent_service.domain.run_record import RunRecord
from hisar_core.db import tenant_session

_INSERT = text("""
    INSERT INTO assistant_runs (tenant_id, id, assistant_slug, channel, started_at, duration_ms, outcome, error_code,
                                error_category, guard_rule, tool_calls, request_id, prompt_tokens, completion_tokens,
                                context_tokens, history_dropped, model_role, turns, retries, fallback_used, finish,
                                timeline, api_run_id)
    VALUES (:t, :id, :slug, :channel, :started, :ms, :outcome, :code, :category, :rule, CAST(:tools AS jsonb),
            :rid, :pt, :ct, :ctx, :hd, :role, :turns, :retries, :fb, :finish, CAST(:timeline AS jsonb), :api_run)
""")


class DbRunLog:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def record(self, tenant_id: UUID, run: RunRecord) -> None:
        tools = [{"tool": c.tool[:120], "ok": c.ok, **({"error": c.error} if c.error else {})}
                 for c in run.tool_calls]
        async with tenant_session(self._sessions, tenant_id) as s:
            await s.execute(_INSERT, {
                "t": tenant_id, "id": uuid.uuid4(), "slug": run.assistant_slug[:80], "channel": run.channel,
                "started": run.started_at, "ms": run.duration_ms, "outcome": run.outcome, "code": run.error_code,
                "category": run.error_category, "rule": run.guard_rule, "tools": json.dumps(tools, ensure_ascii=False),
                "rid": run.request_id, "pt": run.prompt_tokens, "ct": run.completion_tokens,
                "ctx": run.context_tokens, "hd": run.history_dropped, "role": run.model_role, "turns": run.turns,
                "retries": run.retries, "fb": run.fallback_used, "finish": run.finish,
                "timeline": json.dumps(list(run.timeline[:200]), ensure_ascii=False),
                "api_run": UUID(run.api_run_id) if run.api_run_id else None})
