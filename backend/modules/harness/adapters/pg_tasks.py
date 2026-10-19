"""TaskRepository'nin Postgres uygulaması (OT O1, göç 0064): `agent_tasks` ve görevin koşuları (`runs.task_id`).
RLS + açık tenant_id (ANAYASA §7.1). Koşu çıktısından yalnızca cevap metni ve adım sayısı okunur."""
from __future__ import annotations

import json
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from modules.harness.domain.tasks import TIMEZONE, AgentTask, TaskApproval, TaskDraft, TaskRun

_COLS = ("id, name, assistant_id, instructions, cron, owner_subject, notify, enabled, paused_reason, last_run_id, "
         "last_run_at, created_at, level, lowered_reason, CASE WHEN trigger_secret_enc IS NOT NULL THEN 'signed' "
         "WHEN trigger_url_hash IS NOT NULL THEN 'secret_url' ELSE 'none' END AS trigger")
_PUBLIC = {"pending": "queued", "running": "running", "interrupted": "requires_action", "success": "completed",
           "error": "failed"}


def _task(r) -> AgentTask:
    return AgentTask(r.id, r.name, r.assistant_id, r.instructions, r.cron, r.owner_subject, r.notify, r.enabled,
                     r.paused_reason, r.last_run_id, r.last_run_at, r.created_at, r.level, r.trigger,
                     r.lowered_reason)


class PgTaskRepository:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def all(self) -> list[AgentTask]:
        rows = await self._s.execute(text(f"SELECT {_COLS} FROM agent_tasks WHERE tenant_id = :t ORDER BY created_at"),
                                     {"t": self._t})
        return [_task(r) for r in rows]

    async def get(self, task_id: UUID) -> AgentTask | None:
        r = (await self._s.execute(text(f"SELECT {_COLS} FROM agent_tasks WHERE tenant_id = :t AND id = :i"),
                                   {"t": self._t, "i": task_id})).first()
        return _task(r) if r else None

    async def create(self, draft: TaskDraft, owner_subject: str) -> AgentTask:
        r = (await self._s.execute(text(f"""
            INSERT INTO agent_tasks (tenant_id, name, assistant_id, instructions, cron, owner_subject, notify, level)
            VALUES (:t, :n, :a, :i, :c, :o, :no, :lv) RETURNING {_COLS}"""),
            {"t": self._t, "n": draft.name, "a": draft.assistant_id, "i": draft.instructions, "c": draft.cron,
             "o": owner_subject, "no": draft.notify, "lv": draft.level})).one()
        return _task(r)

    async def update(self, task_id: UUID, draft: TaskDraft) -> AgentTask | None:
        r = (await self._s.execute(text(f"""
            UPDATE agent_tasks SET name = :n, assistant_id = :a, instructions = :i, cron = :c, notify = :no,
                   level = :lv, updated_at = now() WHERE tenant_id = :t AND id = :id RETURNING {_COLS}"""),
            {"t": self._t, "id": task_id, "n": draft.name, "a": draft.assistant_id, "i": draft.instructions,
             "c": draft.cron, "no": draft.notify, "lv": draft.level})).first()
        return _task(r) if r else None

    async def delete(self, task_id: UUID) -> None:
        await self._s.execute(text("DELETE FROM agent_tasks WHERE tenant_id = :t AND id = :i"),
                              {"t": self._t, "i": task_id})
        await self.reset_thread(task_id)

    async def reset_thread(self, task_id: UUID) -> None:
        """Görevin thread'i (OT O3 K5: thread kimliği görev kimliği) — görev silinince ya da asistanı değişince
        önceki koşuların durumu gider."""
        params = {"t": self._t, "th": str(task_id)}
        await self._s.execute(text("DELETE FROM checkpoint_writes WHERE tenant_id = :t AND thread_id = :th"), params)
        await self._s.execute(text("DELETE FROM checkpoint_blobs WHERE tenant_id = :t AND thread_id = :th"), params)
        await self._s.execute(text("DELETE FROM checkpoints WHERE tenant_id = :t AND thread_id = :th"), params)

    async def set_enabled(self, task_id: UUID, enabled: bool, reason: str | None) -> None:
        await self._s.execute(text("""
            UPDATE agent_tasks SET enabled = :e, paused_reason = :r, updated_at = now()
             WHERE tenant_id = :t AND id = :i"""),
            {"t": self._t, "i": task_id, "e": enabled, "r": None if enabled else (reason or "")[:300] or None})

    async def record_fire(self, task_id: UUID, run_id: UUID) -> None:
        await self._s.execute(text("""
            UPDATE agent_tasks SET last_run_id = :r, last_run_at = now() WHERE tenant_id = :t AND id = :i"""),
            {"t": self._t, "i": task_id, "r": run_id})

    async def count(self) -> int:
        return (await self._s.execute(text("SELECT count(*) FROM agent_tasks WHERE tenant_id = :t"),
                                      {"t": self._t})).scalar_one()

    async def recent_statuses(self, task_id: UUID, n: int) -> list[str]:
        rows = await self._s.execute(text("""
            SELECT status FROM runs WHERE tenant_id = :t AND task_id = :i ORDER BY created_at DESC LIMIT :n"""),
            {"t": self._t, "i": task_id, "n": n})
        return [r.status for r in rows]

    async def runs_today(self) -> int:
        return (await self._s.execute(text("""
            SELECT count(*) FROM runs WHERE tenant_id = :t AND channel = 'task'
               AND created_at >= date_trunc('day', now() AT TIME ZONE :tz) AT TIME ZONE :tz"""),
            {"t": self._t, "tz": TIMEZONE})).scalar_one()

    async def history(self, task_id: UUID, limit: int) -> list[TaskRun]:
        rows = await self._s.execute(text("""
            SELECT id, status, created_at, duration_ms, output ->> 'text' AS answer, error_code,
                   COALESCE(jsonb_array_length(output -> 'steps'), 0) AS steps,
                   COALESCE(jsonb_path_query_array(output -> 'steps', '$[*] ? (@.dry_run == true)'), '[]')
                       AS proposed,
                   COALESCE(jsonb_path_query_array(output -> 'steps', '$[*] ? (@.auto == true).tool'), '[]') AS auto
              FROM runs WHERE tenant_id = :t AND task_id = :i ORDER BY created_at DESC LIMIT :n"""),
            {"t": self._t, "i": task_id, "n": limit})
        return [TaskRun(r.id, _PUBLIC.get(r.status, r.status), r.created_at, r.duration_ms, r.answer, r.error_code,
                        r.steps, tuple({"tool": p.get("tool"), "arguments": p.get("arguments") or {}}
                                       for p in (r.proposed or []) if isinstance(p, dict)),
                        tuple(str(a) for a in (r.auto or []))) for r in rows]

    async def awaiting(self, owner_subject: str | None) -> list[TaskApproval]:
        """Onay bekleyen görev işlemleri (kademe 2); `owner_subject` verilirse yalnızca onunkiler."""
        rows = await self._s.execute(text("""
            SELECT r.id, r.task_id, t.name, r.required_action -> 'action' AS action, r.updated_at
              FROM runs r JOIN agent_tasks t ON t.tenant_id = r.tenant_id AND t.id = r.task_id
             WHERE r.tenant_id = :t AND r.status = 'interrupted' AND r.required_action IS NOT NULL
               AND (CAST(:o AS text) IS NULL OR t.owner_subject = :o)
             ORDER BY r.updated_at"""), {"t": self._t, "o": owner_subject})
        return [TaskApproval(r.id, r.task_id, r.name, r.action or {}, r.updated_at) for r in rows]

    async def add_event(self, task_id: UUID, body: dict, idempotency_key: str | None) -> tuple[UUID, bool]:
        """(olay kimliği, yeni mi). Aynı `Idempotency-Key` ikinci kez gelirse ilk olay döner (tek koşu)."""
        if idempotency_key:
            row = (await self._s.execute(text("""
                SELECT id FROM task_events WHERE tenant_id = :t AND task_id = :i AND idempotency_key = :k"""),
                {"t": self._t, "i": task_id, "k": idempotency_key})).first()
            if row:
                return row.id, False
        event_id = (await self._s.execute(text("""
            INSERT INTO task_events (tenant_id, task_id, body, idempotency_key)
            VALUES (:t, :i, CAST(:b AS jsonb), :k) RETURNING id"""),
            {"t": self._t, "i": task_id, "b": json.dumps(body, ensure_ascii=False), "k": idempotency_key})).scalar_one()
        return event_id, True

    async def event(self, event_id: UUID) -> dict | list | None:
        row = (await self._s.execute(text("SELECT body FROM task_events WHERE tenant_id = :t AND id = :i"),
                                     {"t": self._t, "i": event_id})).first()
        return row.body if row else None

    async def set_trigger(self, task_id: UUID, secret_enc: str | None, url_hash: str | None) -> None:
        await self._s.execute(text("""
            UPDATE agent_tasks SET trigger_secret_enc = :s, trigger_url_hash = :h, updated_at = now()
             WHERE tenant_id = :t AND id = :i"""), {"t": self._t, "i": task_id, "s": secret_enc, "h": url_hash})

    async def trigger_credentials(self, task_id: UUID) -> tuple[str | None, str | None]:
        """(şifreli imza sırrı, gizli adres özeti)."""
        row = (await self._s.execute(text("""
            SELECT trigger_secret_enc, trigger_url_hash FROM agent_tasks WHERE tenant_id = :t AND id = :i"""),
            {"t": self._t, "i": task_id})).first()
        return (row.trigger_secret_enc, row.trigger_url_hash) if row else (None, None)

    async def set_level(self, task_id: UUID, level: int, lowered_reason: str | None = None) -> None:
        """Kademe 3'e çıkış (onaylı istek) ya da kendiliğinden iniş (neden ve zaman)."""
        await self._s.execute(text("""
            UPDATE agent_tasks SET level = :lv, lowered_reason = :r,
                   lowered_at = CASE WHEN CAST(:r AS text) IS NULL THEN NULL ELSE now() END, updated_at = now()
             WHERE tenant_id = :t AND id = :i"""),
            {"t": self._t, "i": task_id, "lv": level, "r": (lowered_reason or "")[:300] or None})

    async def count_owned(self, owner_subject: str) -> int:
        return (await self._s.execute(text(
            "SELECT count(*) FROM agent_tasks WHERE tenant_id = :t AND owner_subject = :o"),
            {"t": self._t, "o": owner_subject})).scalar_one()
