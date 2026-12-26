"""Görevin onaysız yazmaları (OT O3, göç 0067, ADR-075): bütçe, aynı işlemin tekrarı, üst üste hata → kademe inişi.

runs-worker'da (görev koşusu her zaman arka planda). Argümanın kendisi saklanmaz, yalnızca SHA-256 özeti (§7.7);
denetim kaydı platform sözleşmesiyle, sahibine bildirim işi (platform `notify`) aynı transaction'da.
"""
from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core import metrics
from hisar_core.db import tenant_session
from hisar_core.durable import DbosJobs, JobsClient
from modules.harness.domain.four_eyes import WriteOutcome
from modules.harness.domain.tasks import AUTONOMOUS
from modules.platform.contract import AuditLogFor, Notice, notify_job

LOWERED = "Otomatik yazmalar üst üste başarısız oldu"
# Başarısız yazma (CY2 G4; fren, kademe 4 kapısı ve haftalık özet aynı ölçütle): hata döndü ya da araç süresi
# (`:answer`, sn) geçtiği hâlde sonucu yok. Sonuçsuz yeni satır hâlâ sürüyor olabilir, sayılmaz
FAILED_WRITE = "(w.ok IS FALSE OR (w.ok IS NULL AND w.created_at < now() - make_interval(secs => :answer)))"


class PgTaskAutonomy:
    def __init__(self, sessions: async_sessionmaker[AsyncSession], audit: AuditLogFor,
                 jobs: JobsClient | None) -> None:
        self._sessions, self._audit, self._jobs = sessions, audit, jobs

    async def blocked(self, tenant_id: UUID, task_id: UUID, run_id: UUID, digest: str, per_run: int, per_day: int,
                      dedupe_h: int) -> str | None:
        """Onaysız yapılamıyorsa neden kodu (yazma onaya düşer): over_run | over_day | duplicate."""
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(text("""
                SELECT count(*) FILTER (WHERE run_id = :r) AS run,
                       count(*) FILTER (WHERE created_at >= now() - interval '1 day') AS day,
                       count(*) FILTER (WHERE args_hash = :h AND ok IS NOT FALSE
                                          AND created_at >= now() - make_interval(hours => :dh)) AS dup
                  FROM task_auto_writes WHERE tenant_id = :t AND task_id = :i"""),
                {"t": tenant_id, "i": task_id, "r": run_id, "h": digest, "dh": dedupe_h})).one()
        if row.dup:
            return "duplicate"
        if row.run >= per_run:
            return "over_run"
        return "over_day" if row.day >= per_day else None

    async def record(self, tenant_id: UUID, task_id: UUID, run_id: UUID, connection: str, tool: str, digest: str,
                     subject: str, assistant: str) -> UUID:
        async with tenant_session(self._sessions, tenant_id) as s:
            write_id = (await s.execute(text("""
                INSERT INTO task_auto_writes (tenant_id, task_id, run_id, connection, tool, args_hash)
                VALUES (:t, :i, :r, :c, :tool, :h) RETURNING id"""),
                {"t": tenant_id, "i": task_id, "r": run_id, "c": connection[:120], "tool": tool[:200],
                 "h": digest})).scalar_one()
            await self._audit(s, tenant_id).append("task.auto_write", str(task_id), {
                "by": subject, "assistant": assistant, "connection": connection, "tool": tool[:120],
                "run": str(run_id)}, "system")
        return write_id

    async def unknown(self, tenant_id: UUID, task_id: UUID, run_id: UUID, connection: str, tool: str, digest: str,
                      dedupe_h: int, since: datetime) -> bool:
        async with tenant_session(self._sessions, tenant_id) as s:
            return bool((await s.execute(text("""
                SELECT EXISTS (
                    SELECT 1 FROM task_auto_writes
                     WHERE tenant_id = :t AND task_id = :i AND ok IS NULL
                       AND ((args_hash = :h AND created_at >= now() - make_interval(hours => :dh))
                            OR (run_id = :r AND connection = :c AND tool = :tool AND created_at < :since)))"""),
                {"t": tenant_id, "i": task_id, "r": run_id, "c": connection[:120], "tool": tool[:200], "h": digest,
                 "dh": dedupe_h, "since": since})).scalar_one())

    async def recorded(self, tenant_id: UUID, task_id: UUID, run_id: UUID, digest: str,
                       since: datetime) -> WriteOutcome | None:
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(text("""
                SELECT ok FROM task_auto_writes
                 WHERE tenant_id = :t AND task_id = :i AND run_id = :r AND args_hash = :h AND created_at < :since
                 ORDER BY created_at DESC LIMIT 1"""),
                {"t": tenant_id, "i": task_id, "r": run_id, "h": digest, "since": since})).first()
        if row is None:
            return None
        return WriteOutcome.NO_REPLY if row.ok is None else WriteOutcome.DONE if row.ok else WriteOutcome.ERROR

    async def finish(self, tenant_id: UUID, task_id: UUID, write_id: UUID, *, ok: bool | None, failures_to_lower: int,
                     answer_s: int) -> bool:
        """Sonuç yazılır (cevap gelmediyse satır boş kalır, bu yazma hemen sayılır); başarısızsa son 24 saatteki
        başarısız otomatik yazma sınıra ulaştıysa görev bir kademe iner (4 → 3, 3 → 2; neden + kademe geçmişi + denetim
        + sahibine bildirim). İndiyse True."""
        async with tenant_session(self._sessions, tenant_id) as s:
            await s.execute(text("UPDATE task_auto_writes SET ok = :ok WHERE tenant_id = :t AND id = :w"),
                            {"t": tenant_id, "w": write_id, "ok": ok})
            if ok:
                return False
            failed = (await s.execute(text(f"""
                SELECT count(*) FROM task_auto_writes w
                 WHERE tenant_id = :t AND task_id = :i AND (id = :w OR {FAILED_WRITE})
                   AND created_at >= now() - interval '1 day'"""),
                {"t": tenant_id, "i": task_id, "w": write_id, "answer": answer_s})).scalar_one()
            if failed < failures_to_lower:
                return False
            row = (await s.execute(text("""
                SELECT level, owner_subject FROM agent_tasks WHERE tenant_id = :t AND id = :i FOR UPDATE"""),
                {"t": tenant_id, "i": task_id})).first()
            if row is None or row.level < AUTONOMOUS:       # zaten inmiş
                return False
            owner = row.owner_subject
            await s.execute(text("""
                UPDATE agent_tasks SET level = :lv, lowered_reason = :r, lowered_at = now(), updated_at = now()
                 WHERE tenant_id = :t AND id = :i"""),
                {"t": tenant_id, "i": task_id, "lv": row.level - 1, "r": LOWERED})
            await s.execute(text("""
                INSERT INTO task_level_changes (tenant_id, task_id, from_level, to_level, reason)
                VALUES (:t, :i, :f, :lv, :r)"""),
                {"t": tenant_id, "i": task_id, "f": row.level, "lv": row.level - 1, "r": LOWERED})
            await self._audit(s, tenant_id).append("task.level_lowered", str(task_id),
                                                   {"reason": "auto_failures", "failed": failed}, "system")
            if self._jobs is not None:
                await DbosJobs(s, self._jobs).enqueue(notify_job(
                    tenant_id, Notice.TASK_RUN, f"{task_id}:{write_id}:lowered:{owner}"))
        metrics.observe_task_lowered("auto_failures")
        return True
