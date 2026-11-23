"""Toplu işlerin Postgres uygulaması (göç 0088; SES S5): RLS + açık tenant_id (ANAYASA §7.1). Oluşturma, başlatma,
iptal ve silme denetim kaydıyla aynı transaction'da; iş kuyruğa başlatmayla aynı transaction'da (H17). Denetimde içerik
yok (yalnızca kimlik, eylem, kim)."""
from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.errors import AppError, Shared
from hisar_core.jobs import Job, Jobs
from hisar_core.json_values import is_array
from modules.platform.contract import AuditLogFor
from modules.voice.contract import BATCH_OPEN, Batch, BatchChannel, BatchDraft, BatchItem, BatchStatus, ItemStatus
from modules.voice.ports import BatchFile, ItemResult

_BATCH = """SELECT b.id, b.name, b.channel, b.status, b.language, b.questions, b.night, b.created_by, b.error_code,
       b.created_at, b.started_at, b.finished_at, b.not_before,
       (SELECT count(*) FROM voice_batch_items i WHERE i.tenant_id = b.tenant_id AND i.batch_id = b.id) AS files,
       (SELECT count(*) FROM voice_batch_items i WHERE i.tenant_id = b.tenant_id AND i.batch_id = b.id
           AND i.status = 'done') AS done,
       (SELECT count(*) FROM voice_batch_items i WHERE i.tenant_id = b.tenant_id AND i.batch_id = b.id
           AND i.status = 'failed') AS failed
  FROM voice_batches b"""
_ITEM = """SELECT id, filename, size, status, error_code, duration_s, summary, sentiment, topics, answers, truncated,
       processed_at, content_type, audio_key, transcript_key FROM voice_batch_items"""
_STATE = ("invalid_batch_state", 409, "Toplu iş bu işlem için uygun durumda değil")
_NOT_FOUND = "Toplu iş bulunamadı"


def _batch(r: Row[Any]) -> Batch:
    return Batch(r.id, r.name, BatchChannel(r.channel), BatchStatus(r.status), r.language, tuple(r.questions), r.night,
                 r.created_by, r.files, r.done, r.failed, r.error_code, r.created_at, r.started_at, r.finished_at,
                 r.not_before)


def _answers(value: Any) -> list[Any]:
    """JSONB dizisi (soru, cevap): sürücüden liste gelir; metin gelirse çözülür."""
    return value if is_array(value) else json.loads(value or "[]")


def _file(r: Row[Any]) -> BatchFile:
    answers = _answers(r.answers)
    item = BatchItem(r.id, r.filename, r.size, ItemStatus(r.status), r.error_code, r.duration_s, r.summary, r.sentiment,
                     tuple(r.topics), tuple((a["question"], a["answer"]) for a in answers), r.truncated,
                     r.processed_at)
    return BatchFile(item, r.content_type, r.audio_key, r.transcript_key)


class PgBatchStore:
    def __init__(self, sessions: async_sessionmaker[AsyncSession], audit: AuditLogFor,
                 jobs: Callable[[AsyncSession], Jobs] | None = None) -> None:
        """`jobs`: oturuma bağlı kuyruk (DbosJobs); yalnızca başlatan süreçlerde gerekir."""
        self._sessions, self._audit, self._jobs = sessions, audit, jobs

    async def _one(self, s: AsyncSession, tenant_id: UUID, batch_id: UUID) -> Batch:
        row = (await s.execute(text(_BATCH + " WHERE b.tenant_id = :t AND b.id = :b"),
                               {"t": tenant_id, "b": batch_id})).one_or_none()
        if row is None:
            raise AppError.shared(Shared.NOT_FOUND, _NOT_FOUND)
        return _batch(row)

    async def _log(self, s: AsyncSession, tenant_id: UUID, action: str, batch_id: UUID, actor: str) -> None:
        await self._audit(s, tenant_id).append(action, resource=str(batch_id), actor_type="user",
                                               detail={"by": actor})

    async def create(self, tenant_id: UUID, draft: BatchDraft, channel: str, actor: str,
                     open_limit: int) -> Batch | None:
        async with tenant_session(self._sessions, tenant_id) as s:
            await s.execute(text("SELECT pg_advisory_xact_lock(hashtext('voice_batches:' || :t))"),
                            {"t": str(tenant_id)})
            opened = (await s.execute(text("""
                SELECT count(*) FROM voice_batches WHERE tenant_id = :t AND status = ANY(:open)"""),
                {"t": tenant_id, "open": list(BATCH_OPEN)})).scalar_one()
            if opened >= open_limit:
                return None
            batch_id = (await s.execute(text("""
                INSERT INTO voice_batches (tenant_id, name, channel, language, questions, night, created_by)
                VALUES (:t, :name, :channel, :lang, :questions, :night, :actor) RETURNING id"""),
                {"t": tenant_id, "name": draft.name, "channel": channel, "lang": draft.language,
                 "questions": list(draft.questions), "night": draft.night, "actor": actor})).scalar_one()
            await self._log(s, tenant_id, "voice.batch_created", batch_id, actor)
            return await self._one(s, tenant_id, batch_id)

    async def add_item(self, tenant_id: UUID, batch_id: UUID, item_id: UUID, filename: str, content_type: str,
                       size: int, audio_key: str, files_max: int) -> BatchItem | None:
        async with tenant_session(self._sessions, tenant_id) as s:
            status = (await s.execute(text("""
                SELECT status FROM voice_batches WHERE tenant_id = :t AND id = :b FOR UPDATE"""),
                {"t": tenant_id, "b": batch_id})).scalar_one_or_none()
            if status is None:
                raise AppError.shared(Shared.NOT_FOUND, _NOT_FOUND)
            if status != "draft":
                raise AppError(*_STATE)
            count = (await s.execute(text("""
                SELECT count(*) FROM voice_batch_items WHERE tenant_id = :t AND batch_id = :b"""),
                {"t": tenant_id, "b": batch_id})).scalar_one()
            if count >= files_max:
                return None
            await s.execute(text("""
                INSERT INTO voice_batch_items (tenant_id, id, batch_id, position, filename, content_type, size,
                                               audio_key)
                VALUES (:t, :i, :b, :pos, :name, :ctype, :size, :key)"""),
                {"t": tenant_id, "i": item_id, "b": batch_id, "pos": count + 1, "name": filename,
                 "ctype": content_type, "size": size, "key": audio_key})
            row = (await s.execute(text(_ITEM + " WHERE tenant_id = :t AND id = :i"),
                                   {"t": tenant_id, "i": item_id})).one()
            return _file(row).item

    async def start(self, tenant_id: UUID, batch_id: UUID, key_sealed: str, status: str, not_before: datetime | None,
                    job: Job, actor: str) -> Batch:
        if self._jobs is None:
            raise RuntimeError("PgBatchStore: kuyruk bağlanmadı")
        async with tenant_session(self._sessions, tenant_id) as s:
            updated = (await s.execute(text("""
                UPDATE voice_batches SET status = :status, key_sealed = :key, not_before = :nb
                 WHERE tenant_id = :t AND id = :b AND status = 'draft'
                   AND EXISTS (SELECT 1 FROM voice_batch_items i WHERE i.tenant_id = :t AND i.batch_id = :b)
                RETURNING id"""), {"t": tenant_id, "b": batch_id, "status": status, "key": key_sealed,
                                    "nb": not_before})).scalar_one_or_none()
            if updated is None:
                await self._one(s, tenant_id, batch_id)             # yoksa not_found
                raise AppError(*_STATE)
            await self._jobs(s).enqueue(job)
            await self._log(s, tenant_id, "voice.batch_started", batch_id, actor)
            return await self._one(s, tenant_id, batch_id)

    async def get(self, tenant_id: UUID, batch_id: UUID) -> Batch | None:
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(text(_BATCH + " WHERE b.tenant_id = :t AND b.id = :b"),
                                   {"t": tenant_id, "b": batch_id})).one_or_none()
        return _batch(row) if row else None

    async def files(self, tenant_id: UUID, batch_id: UUID) -> list[BatchFile]:
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = (await s.execute(text(_ITEM + " WHERE tenant_id = :t AND batch_id = :b ORDER BY position"),
                                    {"t": tenant_id, "b": batch_id})).all()
        return [_file(r) for r in rows]

    async def list(self, tenant_id: UUID, actor: str | None) -> list[Batch]:
        where = " WHERE b.tenant_id = :t" + (" AND b.created_by = :actor" if actor else "")
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = (await s.execute(text(_BATCH + where + " ORDER BY b.created_at DESC LIMIT 200"),
                                    {"t": tenant_id, "actor": actor})).all()
        return [_batch(r) for r in rows]

    async def sealed_key(self, tenant_id: UUID, batch_id: UUID) -> str | None:
        async with tenant_session(self._sessions, tenant_id) as s:
            return (await s.execute(text("SELECT key_sealed FROM voice_batches WHERE tenant_id = :t AND id = :b"),
                                    {"t": tenant_id, "b": batch_id})).scalar_one_or_none()

    async def claim(self, tenant_id: UUID, batch_id: UUID) -> bool:
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(text("""
                UPDATE voice_batches SET status = 'running', started_at = coalesce(started_at, now())
                 WHERE tenant_id = :t AND id = :b AND status IN ('queued', 'waiting_window', 'running')
                RETURNING id"""), {"t": tenant_id, "b": batch_id})).scalar_one_or_none()
        return row is not None

    async def finish_item(self, tenant_id: UUID, item_id: UUID, result: ItemResult) -> None:
        async with tenant_session(self._sessions, tenant_id) as s:
            await s.execute(text("""
                UPDATE voice_batch_items SET status = :status, error_code = :err, duration_s = :dur,
                       transcript_key = coalesce(:tkey, transcript_key), summary = :summary, sentiment = :sentiment,
                       topics = :topics, answers = CAST(:answers AS jsonb), truncated = :truncated,
                       processed_at = now()
                 WHERE tenant_id = :t AND id = :i AND status = 'pending'"""),
                {"t": tenant_id, "i": item_id, "status": result.status, "err": result.error_code,
                 "dur": result.duration_s, "tkey": result.transcript_key, "summary": result.summary,
                 "sentiment": result.sentiment, "topics": list(result.topics),
                 "answers": json.dumps([{"question": q, "answer": a} for q, a in result.answers],
                                       ensure_ascii=False),
                 "truncated": result.truncated})

    async def finish(self, tenant_id: UUID, batch_id: UUID, error_code: str | None) -> str:
        async with tenant_session(self._sessions, tenant_id) as s:
            status = (await s.execute(text("""
                UPDATE voice_batches SET status = :status, error_code = :err, key_sealed = NULL,
                       finished_at = now()
                 WHERE tenant_id = :t AND id = :b AND status = 'running' RETURNING status"""),
                {"t": tenant_id, "b": batch_id, "status": "failed" if error_code else "done",
                 "err": error_code})).scalar_one_or_none()
            await s.execute(text("""
                UPDATE voice_batch_items SET status = 'canceled'
                 WHERE tenant_id = :t AND batch_id = :b AND status = 'pending'"""), {"t": tenant_id, "b": batch_id})
        return status or "skipped"

    async def cancel(self, tenant_id: UUID, batch_id: UUID, actor: str) -> Batch:
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(text("""
                UPDATE voice_batches SET status = 'canceled', key_sealed = NULL, finished_at = now()
                 WHERE tenant_id = :t AND id = :b AND status = ANY(:open) RETURNING id"""),
                {"t": tenant_id, "b": batch_id, "open": list(BATCH_OPEN)})).scalar_one_or_none()
            if row is None:
                await self._one(s, tenant_id, batch_id)
                raise AppError(*_STATE)
            await s.execute(text("""
                UPDATE voice_batch_items SET status = 'canceled'
                 WHERE tenant_id = :t AND batch_id = :b AND status = 'pending'"""), {"t": tenant_id, "b": batch_id})
            await self._log(s, tenant_id, "voice.batch_canceled", batch_id, actor)
            return await self._one(s, tenant_id, batch_id)

    async def delete(self, tenant_id: UUID, batch_id: UUID, actor: str) -> list[str]:
        async with tenant_session(self._sessions, tenant_id) as s:
            batch = await self._one(s, tenant_id, batch_id)
            if batch.status in (BatchStatus.WAITING_WINDOW, BatchStatus.QUEUED, BatchStatus.RUNNING):
                raise AppError(*_STATE)
            keys = await self._keys(s, tenant_id, batch_id)
            await s.execute(text("DELETE FROM voice_batches WHERE tenant_id = :t AND id = :b"),
                            {"t": tenant_id, "b": batch_id})
            await self._log(s, tenant_id, "voice.batch_deleted", batch_id, actor)
        return keys

    async def expired(self, tenant_id: UUID, days: int) -> list[tuple[UUID, list[str]]]:
        async with tenant_session(self._sessions, tenant_id) as s:
            ids = (await s.execute(text("""
                SELECT id FROM voice_batches WHERE tenant_id = :t AND (
                  (status IN ('done', 'failed', 'canceled') AND finished_at < now() - make_interval(days => :d))
                  OR (status = 'draft' AND created_at < now() - interval '24 hours'))"""),
                {"t": tenant_id, "d": days})).scalars().all()
            return [(i, await self._keys(s, tenant_id, i)) for i in ids]

    async def purge(self, tenant_id: UUID, batch_id: UUID) -> None:
        async with tenant_session(self._sessions, tenant_id) as s:
            await s.execute(text("DELETE FROM voice_batches WHERE tenant_id = :t AND id = :b"),
                            {"t": tenant_id, "b": batch_id})

    @staticmethod
    async def _keys(s: AsyncSession, tenant_id: UUID, batch_id: UUID) -> list[str]:
        rows = (await s.execute(text("""
            SELECT audio_key, transcript_key FROM voice_batch_items WHERE tenant_id = :t AND batch_id = :b"""),
            {"t": tenant_id, "b": batch_id})).all()
        return [k for r in rows for k in (r.audio_key, r.transcript_key) if k]
