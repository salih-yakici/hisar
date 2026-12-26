"""TaskRepository'nin Postgres uygulaması (OT O1, göç 0064): `agent_tasks` ve görevin koşuları (`runs.task_id`).
RLS + açık tenant_id (ANAYASA §7.1). Koşu çıktısından yalnızca cevap metni ve adım sayısı okunur."""
from __future__ import annotations

import json
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.ext.asyncio import AsyncSession

from hisar_core.db import affected
from hisar_core.json_values import is_object
from modules.harness.adapters.pg_task_autonomy import FAILED_WRITE
from modules.harness.contract import AgentRunStatus
from modules.harness.domain.tasks import AgentTask, TaskApproval, TaskDraft, TaskRun, TaskRunRecord

_COLS = ("id, name, assistant_id, instructions, cron, owner_subject, notify, enabled, paused_reason, last_run_id, "
         "last_run_at, created_at, level, lowered_reason, email_result, "
         "CASE WHEN trigger_secret_enc IS NOT NULL THEN 'signed' "
         "WHEN trigger_url_hash IS NOT NULL THEN 'secret_url' ELSE 'none' END AS trigger, "
         "(SELECT r.status FROM runs r WHERE r.tenant_id = agent_tasks.tenant_id AND r.id = agent_tasks.last_run_id)"
         " AS last_run_status, "
         "(SELECT r.error_code FROM runs r WHERE r.tenant_id = agent_tasks.tenant_id"
         " AND r.id = agent_tasks.last_run_id) AS last_error_code, "
         # Üst üste hata (son açılış / düzenlemeden beri, hatasız son koşudan sonra): otomatik durdurmanın sayacı
         "(SELECT count(*) FROM runs r WHERE r.tenant_id = agent_tasks.tenant_id AND r.task_id = agent_tasks.id"
         " AND r.status = 'error' AND r.created_at > agent_tasks.updated_at AND r.created_at > COALESCE("
         "(SELECT max(k.created_at) FROM runs k WHERE k.tenant_id = agent_tasks.tenant_id"
         " AND k.task_id = agent_tasks.id AND k.status <> 'error'), '-infinity')) AS failure_streak")
_PUBLIC = {"pending": "queued", "running": "running", "interrupted": "requires_action", "success": "completed",
           "error": "failed"}


def _task(r: Row[Any]) -> AgentTask:
    return AgentTask(r.id, r.name, r.assistant_id, r.instructions, r.cron, r.owner_subject, r.notify, r.enabled,
                     r.paused_reason, r.last_run_id, r.last_run_at, r.created_at, r.level, r.trigger,
                     r.lowered_reason, r.email_result,
                     _PUBLIC.get(r.last_run_status, r.last_run_status) if r.last_run_status else None,
                     r.last_error_code, int(r.failure_streak))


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
            INSERT INTO agent_tasks (tenant_id, name, assistant_id, instructions, cron, owner_subject, notify, level,
                                     email_result)
            VALUES (:t, :n, :a, :i, :c, :o, :no, :lv, :em) RETURNING {_COLS}"""),
            {"t": self._t, "n": draft.name, "a": draft.assistant_id, "i": draft.instructions, "c": draft.cron,
             "o": owner_subject, "no": draft.notify, "lv": draft.level, "em": draft.email_result})).one()
        return _task(r)

    async def update(self, task_id: UUID, draft: TaskDraft) -> AgentTask | None:
        r = (await self._s.execute(text(f"""
            UPDATE agent_tasks SET name = :n, assistant_id = :a, instructions = :i, cron = :c, notify = :no,
                   level = :lv, email_result = :em, updated_at = now()
             WHERE tenant_id = :t AND id = :id RETURNING {_COLS}"""),
            {"t": self._t, "id": task_id, "n": draft.name, "a": draft.assistant_id, "i": draft.instructions,
             "c": draft.cron, "no": draft.notify, "lv": draft.level, "em": draft.email_result})).first()
        return _task(r) if r else None

    async def delete(self, task_id: UUID) -> None:
        await self._s.execute(text("DELETE FROM agent_tasks WHERE tenant_id = :t AND id = :i"),
                              {"t": self._t, "i": task_id})
        await self.reset_thread(task_id, runs=True)
        await self.forget(task_id)

    async def reset_thread(self, task_id: UUID, *, runs: bool = False) -> None:
        """Görevin eski ortak thread'i (OT O3 K5: thread kimliği görev kimliği; AM2'den beri yazılmaz) ve `runs` ise
        koşularının kendi thread'leri (AM2; koşu dökümü) — görev silinince hepsi, asistanı değişince yalnızca eski
        ortak thread gider."""
        threads = "thread_id = :th" + (
            " OR thread_id IN (SELECT thread_id::text FROM runs WHERE tenant_id = :t AND task_id = :task"
            " AND thread_id IS NOT NULL)" if runs else "")
        params = {"t": self._t, "th": str(task_id), **({"task": task_id} if runs else {})}
        await self._s.execute(text(f"DELETE FROM checkpoint_writes WHERE tenant_id = :t AND ({threads})"), params)
        await self._s.execute(text(f"DELETE FROM checkpoint_blobs WHERE tenant_id = :t AND ({threads})"), params)
        await self._s.execute(text(f"DELETE FROM checkpoints WHERE tenant_id = :t AND ({threads})"), params)

    async def set_enabled(self, task_id: UUID, *, enabled: bool, reason: str | None) -> None:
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
        """Son koşuların durumu, görevin son açılışından / düzenlenmesinden beri: "Başlat" hata serisini sıfırlar
        (yoksa eski hatalar her tetikte görevi yeniden durdurur, görev bir daha koşamaz)."""
        rows = await self._s.execute(text("""
            SELECT status FROM runs WHERE tenant_id = :t AND task_id = :i
               AND created_at > (SELECT updated_at FROM agent_tasks WHERE tenant_id = :t AND id = :i)
             ORDER BY created_at DESC LIMIT :n"""),
            {"t": self._t, "i": task_id, "n": n})
        return [r.status for r in rows]

    async def runs_today(self, timezone: str) -> int:
        return (await self._s.execute(text("""
            SELECT count(*) FROM runs WHERE tenant_id = :t AND channel = 'task'
               AND created_at >= date_trunc('day', now() AT TIME ZONE :tz) AT TIME ZONE :tz"""),
            {"t": self._t, "tz": timezone})).scalar_one()

    async def history(self, task_id: UUID, limit: int) -> list[TaskRun]:
        rows = await self._s.execute(text("""
            SELECT id, status, created_at, duration_ms, output ->> 'text' AS answer, error_code,
                   COALESCE(jsonb_array_length(output -> 'steps'), 0) AS steps,
                   COALESCE(jsonb_path_query_array(output -> 'steps', '$[*] ? (@.dry_run == true)'), '[]')
                       AS proposed,
                   COALESCE(jsonb_path_query_array(output -> 'steps', '$[*] ? (@.auto == true).tool'), '[]') AS auto
              FROM runs WHERE tenant_id = :t AND task_id = :i ORDER BY created_at DESC LIMIT :n"""),
            {"t": self._t, "i": task_id, "n": limit})
        return [TaskRun(r.id, AgentRunStatus(_PUBLIC.get(r.status, r.status)), r.created_at, r.duration_ms, r.answer,
                        r.error_code, r.steps, tuple({"tool": p.get("tool"), "arguments": p.get("arguments") or {}}
                                       for p in (r.proposed or ()) if is_object(p)),
                        tuple(str(a) for a in (r.auto or ()))) for r in rows]

    async def run_record(self, task_id: UUID, run_id: UUID) -> TaskRunRecord | None:
        row = (await self._s.execute(text("""
            SELECT status, thread_id, output, error_code FROM runs
             WHERE tenant_id = :t AND id = :r AND task_id = :i"""),
            {"t": self._t, "r": run_id, "i": task_id})).first()
        if row is None:
            return None
        output = row.output if is_object(row.output) or row.output is None else json.loads(row.output)
        return TaskRunRecord(AgentRunStatus(_PUBLIC.get(row.status, row.status)), row.thread_id, output, row.error_code)

    async def run_answer(self, task_id: UUID, run_id: UUID) -> str | None:
        """TB3: görevin tamamlanmış koşusunun cevap metni (e-posta gönderiminde, maskelenmeden önce)."""
        return (await self._s.execute(text("""
            SELECT output ->> 'text' FROM runs
             WHERE tenant_id = :t AND id = :r AND task_id = :i AND status = 'success'"""),
            {"t": self._t, "r": run_id, "i": task_id})).scalar_one_or_none()

    async def awaiting(self, owner_subject: str | None) -> list[TaskApproval]:
        """Onay bekleyen görev işlemleri (kademe 2); `owner_subject` verilirse yalnızca onunkiler."""
        rows = await self._s.execute(text("""
            SELECT r.id, r.task_id, t.name, r.required_action -> 'action' AS action, r.updated_at
              FROM runs r JOIN agent_tasks t ON t.tenant_id = r.tenant_id AND t.id = r.task_id
             WHERE r.tenant_id = :t AND r.status = 'interrupted' AND r.required_action IS NOT NULL
               AND (CAST(:o AS text) IS NULL OR t.owner_subject = :o)
             ORDER BY r.updated_at"""), {"t": self._t, "o": owner_subject})
        return [TaskApproval(r.id, r.task_id, r.name, r.action or {}, r.updated_at) for r in rows]

    async def add_event(self, task_id: UUID, body: dict[str, Any], idempotency_key: str | None) -> tuple[UUID, bool]:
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

    async def event(self, event_id: UUID) -> dict[str, Any] | list[Any] | None:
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
        """Kademe 3–4'e çıkış (onaylı istek) ya da kendiliğinden iniş (neden ve zaman); kademe geçmişine yazılır."""
        await self._s.execute(text("""
            INSERT INTO task_level_changes (tenant_id, task_id, from_level, to_level, reason)
            SELECT tenant_id, id, level, :lv, :r FROM agent_tasks
             WHERE tenant_id = :t AND id = :i AND level <> :lv"""),
            {"t": self._t, "i": task_id, "lv": level, "r": (lowered_reason or "")[:300] or None})
        await self._s.execute(text("""
            UPDATE agent_tasks SET level = :lv, lowered_reason = :r,
                   lowered_at = CASE WHEN CAST(:r AS text) IS NULL THEN NULL ELSE now() END, updated_at = now()
             WHERE tenant_id = :t AND id = :i"""),
            {"t": self._t, "i": task_id, "lv": level, "r": (lowered_reason or "")[:300] or None})

    async def autonomy_history(self, task_id: UUID, days: int, answer_s: int) -> tuple[datetime | None, int, int, int]:
        """Kademe 4 kapısı (OT O4): (kademe 3'e son çıkış, son `days` günde iniş sayısı, onaysız yazma, başarısız)."""
        row = (await self._s.execute(text(f"""
            SELECT (SELECT max(created_at) FROM task_level_changes
                     WHERE tenant_id = :t AND task_id = :i AND to_level = 3 AND from_level < 3) AS since,
                   (SELECT count(*) FROM task_level_changes
                     WHERE tenant_id = :t AND task_id = :i AND to_level < from_level
                       AND created_at >= now() - make_interval(days => :d)) AS lowerings,
                   (SELECT count(*) FROM task_auto_writes
                     WHERE tenant_id = :t AND task_id = :i
                       AND created_at >= now() - make_interval(days => :d)) AS writes,
                   (SELECT count(*) FROM task_auto_writes w
                     WHERE tenant_id = :t AND task_id = :i AND {FAILED_WRITE}
                       AND created_at >= now() - make_interval(days => :d)) AS failed"""),
            {"t": self._t, "i": task_id, "d": days, "answer": answer_s})).one()
        return row.since, row.lowerings, row.writes, row.failed

    async def memory(self, task_id: UUID) -> list[tuple[str, str, datetime]]:
        """Görev belleği (OT O4): LangGraph store'unun bu görevdeki kayıtları (anahtar, not, güncellenme). Ad alanı
        paketin biçimiyle `task.<görev>`."""
        rows = await self._s.execute(text("""
            SELECT key, value ->> 'note' AS note, updated_at FROM store
             WHERE tenant_id = :t AND prefix = :p ORDER BY updated_at DESC"""),
            {"t": self._t, "p": f"task.{task_id}"})
        return [(r.key, r.note or "", r.updated_at) for r in rows]

    async def forget(self, task_id: UUID, key: str | None = None) -> int:
        """Bellekten bir kayıt (anahtar) ya da hepsi (görev silinince)."""
        return (await affected(self._s, text("""
            DELETE FROM store WHERE tenant_id = :t AND prefix = :p AND (CAST(:k AS text) IS NULL OR key = :k)"""),
            {"t": self._t, "p": f"task.{task_id}", "k": key}))

    async def weekly(self, owner_subject: str | None, answer_s: int) -> list[tuple[str, int, int, int]]:
        """Son 7 gün, sahibine göre (OT O4 özeti): (sahibi, onaysız yazma, başarısız, kademe inişi). `owner_subject`
        verilirse yalnızca onunki."""
        rows = await self._s.execute(text(f"""
            SELECT t.owner_subject,
                   count(w.id) FILTER (WHERE w.id IS NOT NULL) AS writes,
                   count(w.id) FILTER (WHERE {FAILED_WRITE}) AS failed,
                   (SELECT count(*) FROM task_level_changes c JOIN agent_tasks t2
                        ON t2.tenant_id = c.tenant_id AND t2.id = c.task_id
                     WHERE c.tenant_id = :t AND t2.owner_subject = t.owner_subject AND c.to_level < c.from_level
                       AND c.created_at >= now() - interval '7 days') AS lowered
              FROM agent_tasks t
              LEFT JOIN task_auto_writes w ON w.tenant_id = t.tenant_id AND w.task_id = t.id
                                          AND w.created_at >= now() - interval '7 days'
             WHERE t.tenant_id = :t AND (CAST(:o AS text) IS NULL OR t.owner_subject = :o)
             GROUP BY t.owner_subject"""), {"t": self._t, "o": owner_subject, "answer": answer_s})
        return [(r.owner_subject, r.writes, r.failed, r.lowered) for r in rows]

    async def full_autonomy(self) -> bool:
        """Kurumun "tam otonomiye izin ver" ayarı (OT O4; yalnızca owner, varsayılan kapalı)."""
        return bool((await self._s.execute(text("SELECT full_autonomy FROM task_settings WHERE tenant_id = :t"),
                                           {"t": self._t})).scalar_one_or_none())

    async def set_full_autonomy(self, *, on: bool, actor: str) -> None:
        await self._s.execute(text("""
            INSERT INTO task_settings (tenant_id, full_autonomy, changed_by) VALUES (:t, :on, :by)
            ON CONFLICT (tenant_id) DO UPDATE SET full_autonomy = :on, changed_by = :by, changed_at = now()"""),
            {"t": self._t, "on": on, "by": actor[:200]})

    async def count_owned(self, owner_subject: str) -> int:
        return (await self._s.execute(text(
            "SELECT count(*) FROM agent_tasks WHERE tenant_id = :t AND owner_subject = :o"),
            {"t": self._t, "o": owner_subject})).scalar_one()
