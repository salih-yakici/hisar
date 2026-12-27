"""RunStore'un Postgres uygulaması (göç 0055 `runs`, H20 adım 7): tenant_session (RLS) + açık tenant_id (ANAYASA §7.1).

Tabloda Agent Protocol durumları (pending, running, interrupted, success, error); çalıştırma API'sinin durum adları
(ADR-046, docs/03) burada eşlenir — dış sözleşme değişmez. Onayda duran ve iptal edilen ikisi de `interrupted`:
bekleyen işlem varsa `requires_action`, yoksa `cancelled`.

Arka plan koşusu (H20 adım 7b): satır ve DBOS işi aynı transaction'da (`DbosJobs`); işçinin yürütme verisi (şifreli
anahtar, satır içi dosyalar, devam kararı) koşu pending / running dışına çıkınca boşalır (göç 0056 CHECK)."""
from __future__ import annotations

import json
from typing import Any, Literal
from uuid import UUID

import anyio
from sqlalchemy import Row, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.durable import DbosJobs, JobsClient
from hisar_core.errors import AppError
from hisar_core.json_values import is_object
from modules.harness.adapters.pg_pending_actions import interrupt_writes
from modules.harness.contract import AgentRunStatus
from modules.harness.domain.assistant import ASSISTANT_PREFIX
from modules.harness.domain.run import ACTIVE, Claimed, Reservation, Run
from modules.harness.ports import run_job
from modules.platform.contract import Idempotency, IdempotencyFor

_FIELDS = ("id", "tenant_id", "key_ref", "key_alias", "model", "status", "input", "output", "required_action",
           "error_code", "created_at", "updated_at", "thread_id", "task_id")
_COLS = ", ".join(_FIELDS) + ", key_sealed IS NOT NULL AS durable"
# Koşu kuyruktan çıkınca (pending / running dışı) yürütme verisi boşalır
_CLEAR = ("key_sealed = CASE WHEN :st IN ('pending', 'running') THEN key_sealed END, "
          "input_files = CASE WHEN :st IN ('pending', 'running') THEN input_files END, "
          "command = CASE WHEN :st IN ('pending', 'running') THEN command END")
STALE = "45 minutes"     # istek sürecindeki koşu bu süreden uzun running ise süreç düşmüştür (RUN_STALE ile aynı)
INTERRUPTED = "interrupted"     # istek sürecinde yarım kalan koşunun hata kodu
_TO_DB = {"queued": "pending", "running": "running", "requires_action": "interrupted", "completed": "success",
          "failed": "error", "cancelled": "interrupted"}
_FROM_DB = {"pending": "queued", "running": "running", "success": "completed", "error": "failed"}


def api_status(status: str, required_action: object) -> AgentRunStatus:
    if status == "interrupted":
        return AgentRunStatus.REQUIRES_ACTION if required_action else AgentRunStatus.CANCELLED
    return AgentRunStatus(_FROM_DB[status])


def _json(v: Any) -> dict[str, Any] | None:
    return v if v is None or is_object(v) else json.loads(v)


def _slug(model: str) -> str | None:
    """Koşu kaydının ajanı: studio asistanı öneksiz, kurulu ajan tam kimlikle (`agent:<ad>`, MP adım 4 D2)."""
    return model.removeprefix(ASSISTANT_PREFIX).split("@")[0][:80] or None


def _run(r: Row[Any]) -> Run:
    required = _json(r.required_action)
    return Run(r.id, r.tenant_id, r.key_ref, r.key_alias, r.model, api_status(r.status, required), _json(r.input) or {},
               _json(r.output), required, r.error_code, r.created_at, r.updated_at, bool(r.durable), r.thread_id,
               r.task_id)


async def _find(s: AsyncSession, tenant_id: UUID, run_id: UUID, lock: str = "") -> Run | None:
    row = (await s.execute(text(f"SELECT {_COLS} FROM runs WHERE tenant_id = :t AND id = :id{lock}"),
                           {"t": tenant_id, "id": run_id})).first()
    return _run(row) if row else None


class PgRunStore:
    def __init__(self, sessions: async_sessionmaker[AsyncSession], jobs: JobsClient | None = None,
                 idempotency: IdempotencyFor | None = None) -> None:
        # jobs: arka plan koşusunu kuyruğa koyan istemci (yalnızca üretici; işçide gerekmez); idempotency: koşuyla aynı
        # işlemde yazılan `Idempotency-Key` kaydı (platform sözleşmesi, CY2)
        self._sessions, self._jobs, self._idempotency = sessions, jobs, idempotency

    async def create(self, tenant_id: UUID, key_ref: str, key_alias: str | None, model: str, status: str,
                     input: dict[str, Any]) -> Run:
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(text(f"""
                INSERT INTO runs (tenant_id, key_ref, key_alias, model, status, input, channel, assistant_slug)
                VALUES (:t, :k, :a, :m, :st, CAST(:i AS jsonb), 'api', :slug) RETURNING {_COLS}"""),
                {"t": tenant_id, "k": key_ref, "a": key_alias, "m": model, "st": _TO_DB[status],
                 "slug": _slug(model),
                 "i": json.dumps(input, ensure_ascii=False)})).one()
        return _run(row)

    async def get(self, tenant_id: UUID, run_id: UUID, key_ref: str) -> Run | None:
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(text(f"""
                SELECT {_COLS} FROM runs WHERE tenant_id = :t AND id = :id AND key_ref = :k"""),
                {"t": tenant_id, "id": run_id, "k": key_ref})).first()
        return _run(row) if row else None

    async def get_task_run(self, tenant_id: UUID, run_id: UUID, task_id: UUID) -> Run | None:
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(text(f"""
                SELECT {_COLS} FROM runs WHERE tenant_id = :t AND id = :id AND task_id = :task"""),
                {"t": tenant_id, "id": run_id, "task": task_id})).first()
        return _run(row) if row else None

    async def update(self, tenant_id: UUID, run_id: UUID, status: str, output: dict[str, Any] | None = None,
                     required_action: dict[str, Any] | None = None, error_code: str | None = None) -> Run:
        """Koşunun durumu; iptal edilmiş kapsamda da tamamlanır (`Gate.leave` gibi): istemci koptuğunda Starlette isteği
        anyio ile iptal eder, korumasız yazma yarıda kalır, koşu `running` ve açık yazması sonuçsuz görünürdü (CY2).
        `interrupted` yalnız süren koşuya yazılır: istemci iptalden ya da sonuç yazıldıktan sonra da kopabilir."""
        with anyio.CancelScope(shield=True):
            return await self._update(tenant_id, run_id, status, output, required_action, error_code)
        raise RuntimeError("koşu durumu yazılmadı")     # kapsam hiç iptal edilmez: buraya düşülmez (tip denetimi)

    async def _update(self, tenant_id: UUID, run_id: UUID, status: str, output: dict[str, Any] | None,
                      required_action: dict[str, Any] | None, error_code: str | None) -> Run:
        async with tenant_session(self._sessions, tenant_id) as s:
            if error_code == INTERRUPTED:
                now = await _find(s, tenant_id, run_id, " FOR UPDATE")
                if now is not None and now.status not in ACTIVE:
                    return now
            row = (await s.execute(text(f"""
                UPDATE runs SET status = :st, output = coalesce(CAST(:o AS jsonb), output),
                       required_action = CAST(:ra AS jsonb), error_code = coalesce(:e, error_code), {_CLEAR}
                 WHERE tenant_id = :t AND id = :id RETURNING {_COLS}"""),
                {"t": tenant_id, "id": run_id, "st": _TO_DB[status],
                 "o": json.dumps(output, ensure_ascii=False) if output is not None else None,
                 "ra": json.dumps(required_action, ensure_ascii=False) if required_action else None,
                 "e": error_code})).one()
            if status == AgentRunStatus.CANCELLED or error_code == INTERRUPTED:    # yarım kaldı: açık yazmaları (CY2)
                await interrupt_writes(s, tenant_id, str(row.thread_id or run_id), row.created_at)
        return _run(row)

    async def enqueue(self, tenant_id: UUID, run_id: UUID, key_ref: str, key_alias: str | None, model: str,
                      input: dict[str, Any], key_sealed: str, files: dict[str, str], *, limit: int,
                      thread_id: UUID | None = None, command: dict[str, Any] | None = None, channel: str = "api",
                      task_id: UUID | None = None, reservation: Reservation | None = None) -> Run | None:
        async with tenant_session(self._sessions, tenant_id) as s:
            keys = self._keys(s, tenant_id) if reservation is not None else None
            if keys is not None and reservation is not None:
                stored = await keys.reserve(reservation.scope, reservation.key, reservation.request_hash)
                if stored is not None:                       # tekrar: kurum sınırına bakılmaz, ilk koşu döner
                    first = await _find(s, tenant_id, UUID(stored["run_id"]))
                    if first is None:
                        raise AppError("run_not_found", 404, "Çalıştırma bulunamadı")
                    return first
            # Kiracı başına sınır (background_runs_per_tenant): eşzamanlı iki istek sınırı bir aşabilir; kabul
            row = (await s.execute(text(f"""
                INSERT INTO runs (tenant_id, id, thread_id, key_ref, key_alias, model, status, input, channel,
                                  assistant_slug, key_sealed, input_files, command, task_id)
                SELECT :t, :id, :th, :k, :a, :m, 'pending', CAST(:i AS jsonb), :ch, :slug, :ks, CAST(:f AS jsonb),
                       CAST(:c AS jsonb), :task
                 WHERE (SELECT count(*) FROM runs WHERE tenant_id = :t AND key_sealed IS NOT NULL
                          AND status IN ('pending', 'running')) < :lim
                RETURNING {_COLS}"""),
                {"t": tenant_id, "id": run_id, "th": thread_id, "k": key_ref, "a": key_alias, "m": model,
                 "slug": _slug(model), "i": json.dumps(input, ensure_ascii=False), "ks": key_sealed,
                 "f": json.dumps(files) if files else None, "c": json.dumps(command) if command else None,
                 "lim": limit, "ch": channel, "task": task_id})).first()
            if keys is not None and reservation is not None:
                if row is None:                              # sınır dolu: koşu yok, anahtar da yok
                    await keys.release(reservation.scope, reservation.key)
                else:
                    await keys.complete(reservation.scope, reservation.key, {"run_id": str(run_id)})
            if row is None:
                return None
            await DbosJobs(s, self._client()).enqueue(run_job(tenant_id, run_id, thread_id=thread_id,
                                                               task_id=task_id))
        return _run(row)

    async def start_thread_run(self, tenant_id: UUID, run_id: UUID, thread_id: UUID, key_ref: str,
                               key_alias: str | None, model: str, input: dict[str, Any]) -> Run | None:
        try:
            async with tenant_session(self._sessions, tenant_id) as s:
                # İstek sürecinde yarım kalmış koşu (süreç düştü) thread'i kilitlemesin: bayatsa hata (interrupted)
                stale = await s.execute(text("""
                    UPDATE runs SET status = 'error', error_code = :code
                     WHERE tenant_id = :t AND thread_id = :th AND status = 'running' AND key_sealed IS NULL
                       AND updated_at < now() - CAST(:stale AS interval) RETURNING created_at"""),
                    {"t": tenant_id, "th": thread_id, "stale": STALE, "code": INTERRUPTED})
                for since in stale.scalars().all():
                    await interrupt_writes(s, tenant_id, str(thread_id), since)
                row = (await s.execute(text(f"""
                    INSERT INTO runs (tenant_id, id, thread_id, key_ref, key_alias, model, status, input, channel,
                                      assistant_slug)
                    SELECT :t, :id, :th, :k, :a, :m, 'running', CAST(:i AS jsonb), 'api', :slug
                     WHERE NOT EXISTS (SELECT 1 FROM runs WHERE tenant_id = :t AND thread_id = :th
                                          AND status IN ('pending', 'running'))
                    RETURNING {_COLS}"""),
                    {"t": tenant_id, "id": run_id, "th": thread_id, "k": key_ref, "a": key_alias, "m": model,
                     "slug": _slug(model), "i": json.dumps(input, ensure_ascii=False)})).first()
        except IntegrityError:                  # aynı anda başka koşu running oldu (runs_thread_running)
            return None
        return _run(row) if row else None

    async def thread_runs(self, tenant_id: UUID, thread_id: UUID, key_ref: str, limit: int, offset: int,
                          status: str | None = None) -> list[Run]:
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = await s.execute(text(f"""
                SELECT {_COLS} FROM runs
                 WHERE tenant_id = :t AND thread_id = :th AND key_ref = :k
                   AND (CAST(:st AS text) IS NULL OR status = :st)
                 ORDER BY created_at DESC, id LIMIT :n OFFSET :o"""),
                {"t": tenant_id, "th": thread_id, "k": key_ref, "st": status, "n": limit, "o": offset})
        return [_run(r) for r in rows]

    async def last_thread_run(self, tenant_id: UUID, thread_id: UUID) -> Run | None:
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(text(f"""
                SELECT {_COLS} FROM runs WHERE tenant_id = :t AND thread_id = :th
                 ORDER BY created_at DESC, id LIMIT 1"""), {"t": tenant_id, "th": thread_id})).first()
        return _run(row) if row else None

    async def thread_activity(self, tenant_id: UUID, thread_ids: list[UUID] | None = None) -> dict[UUID, str]:
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = await s.execute(text("""
                SELECT thread_id,
                       CASE WHEN bool_or(status IN ('pending', 'running')) THEN 'busy'
                            ELSE (array_agg(CASE WHEN status = 'interrupted' AND required_action IS NOT NULL
                                                 THEN 'interrupted' WHEN status = 'error' THEN 'error' ELSE 'idle'
                                            END ORDER BY created_at DESC, id))[1] END AS activity
                  FROM runs
                 WHERE tenant_id = :t AND thread_id IS NOT NULL
                   AND (CAST(:ids AS uuid[]) IS NULL OR thread_id = ANY(CAST(:ids AS uuid[])))
                 GROUP BY thread_id"""), {"t": tenant_id, "ids": thread_ids})
        return {r.thread_id: r.activity for r in rows if r.activity != "idle"}

    async def delete_run(self, tenant_id: UUID, run_id: UUID, key_ref: str) -> bool | None:
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(text("""
                SELECT status FROM runs WHERE tenant_id = :t AND id = :id AND key_ref = :k FOR UPDATE"""),
                {"t": tenant_id, "id": run_id, "k": key_ref})).first()
            if row is None:
                return None
            if row.status in ("pending", "running"):
                return False
            await s.execute(text("DELETE FROM runs WHERE tenant_id = :t AND (id = :id OR parent_id = :id)"),
                            {"t": tenant_id, "id": run_id})
        return True

    async def requeue(self, tenant_id: UUID, run_id: UUID, action_id: UUID, key_ref: str, key_sealed: str,
                      command: dict[str, Any]) -> Run | None:
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(text(f"""
                UPDATE runs SET status = 'pending', key_ref = :kr, key_sealed = :ks, command = CAST(:c AS jsonb)
                 WHERE tenant_id = :t AND id = :id AND status = 'interrupted'
                   AND required_action -> 'action' ->> 'id' = :aid RETURNING {_COLS}"""),
                {"t": tenant_id, "id": run_id, "aid": str(action_id), "kr": key_ref, "ks": key_sealed,
                 "c": json.dumps(command)})).first()
            if row is None:
                return None
            run = _run(row)
            await DbosJobs(s, self._client()).enqueue(run_job(tenant_id, run_id, str(action_id),
                                                               thread_id=run.thread_id, task_id=run.task_id))
        return run

    async def claim(self, tenant_id: UUID, run_id: UUID) -> Claimed | Literal["busy"] | None:
        """Tek işçi (DBOS işi tek yürütücüde): pending → running. Zaten running ise düşen işin kurtarılmasıdır.
        Thread'de başka koşu sürüyorsa (istek sürecinde) "busy"."""
        try:
            async with tenant_session(self._sessions, tenant_id) as s:
                row = (await s.execute(text(f"""
                WITH prev AS (SELECT id, status FROM runs WHERE tenant_id = :t AND id = :id FOR UPDATE)
                UPDATE runs r SET status = 'running' FROM prev
                 WHERE r.tenant_id = :t AND r.id = prev.id AND prev.status IN ('pending', 'running')
                   AND r.key_sealed IS NOT NULL
                RETURNING {", ".join("r." + c for c in _FIELDS)}, true AS durable, r.key_sealed, r.input_files,
                          r.command, prev.status = 'running' AS recovered"""),
                    {"t": tenant_id, "id": run_id})).first()
        except IntegrityError:                  # runs_thread_running
            return "busy"
        if row is None:
            return None
        return Claimed(_run(row), row.key_sealed, _json(row.input_files) or {}, _json(row.command),
                       bool(row.recovered))

    def _client(self) -> JobsClient:
        if self._jobs is None:
            raise RuntimeError("koşu kuyruğu bağlanmadı (PgRunStore jobs)")
        return self._jobs

    def _keys(self, s: AsyncSession, tenant_id: UUID) -> Idempotency:
        if self._idempotency is None:
            raise RuntimeError("idempotency kaydı bağlanmadı (PgRunStore idempotency)")
        return self._idempotency(s, tenant_id)

    async def status(self, tenant_id: UUID, run_id: UUID) -> str | None:
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(text("SELECT status, required_action FROM runs WHERE tenant_id = :t AND id = :id"),
                                   {"t": tenant_id, "id": run_id})).first()
        return api_status(row.status, _json(row.required_action)) if row else None

    async def find(self, tenant_id: UUID, run_id: UUID) -> Run | None:
        async with tenant_session(self._sessions, tenant_id) as s:
            return await _find(s, tenant_id, run_id)

    async def file(self, tenant_id: UUID, run_id: UUID, file_id: UUID) -> tuple[str, str, str] | None:
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(text("""
                SELECT name, content_type, object_key FROM generated_files
                 WHERE tenant_id = :t AND id = :f AND run_id = :r AND expires_at > now()"""),
                {"t": tenant_id, "f": file_id, "r": run_id})).first()
        return (row.name, row.content_type, row.object_key) if row else None
