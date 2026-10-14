"""RunStore'un Postgres uygulaması (göç 0055 `runs`, H20 adım 7): tenant_session (RLS) + açık tenant_id (ANAYASA §7.1).

Tabloda Agent Protocol durumları (pending, running, interrupted, success, error); çalıştırma API'sinin durum adları
(ADR-046, docs/03) burada eşlenir — dış sözleşme değişmez. Onayda duran ve iptal edilen ikisi de `interrupted`:
bekleyen işlem varsa `requires_action`, yoksa `cancelled`.

Arka plan koşusu (H20 adım 7b): satır ve DBOS işi aynı transaction'da (`DbosJobs`); işçinin yürütme verisi (şifreli
anahtar, satır içi dosyalar, devam kararı) koşu pending / running dışına çıkınca boşalır (göç 0056 CHECK)."""
from __future__ import annotations

import json
from uuid import UUID

from dbos import DBOSClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from agent_service.domain.run import Claimed, Run
from agent_service.ports import run_job
from hisar_core.db import tenant_session
from hisar_core.durable import DbosJobs

_FIELDS = ("id", "tenant_id", "key_ref", "key_alias", "model", "status", "input", "output", "required_action",
           "error_code", "created_at", "updated_at")
_COLS = ", ".join(_FIELDS) + ", key_sealed IS NOT NULL AS durable"
# Koşu kuyruktan çıkınca (pending / running dışı) yürütme verisi boşalır
_CLEAR = ("key_sealed = CASE WHEN :st IN ('pending', 'running') THEN key_sealed END, "
          "input_files = CASE WHEN :st IN ('pending', 'running') THEN input_files END, "
          "command = CASE WHEN :st IN ('pending', 'running') THEN command END")
_TO_DB = {"queued": "pending", "running": "running", "requires_action": "interrupted", "completed": "success",
          "failed": "error", "cancelled": "interrupted"}
_FROM_DB = {"pending": "queued", "running": "running", "success": "completed", "error": "failed"}


def api_status(status: str, required_action: object) -> str:
    if status == "interrupted":
        return "requires_action" if required_action else "cancelled"
    return _FROM_DB[status]


def _json(v):
    return v if v is None or isinstance(v, dict) else json.loads(v)


def _run(r) -> Run:
    required = _json(r.required_action)
    return Run(r.id, r.tenant_id, r.key_ref, r.key_alias, r.model, api_status(r.status, required), _json(r.input),
               _json(r.output), required, r.error_code, r.created_at, r.updated_at, bool(r.durable))


class DbRunStore:
    def __init__(self, sessions: async_sessionmaker[AsyncSession], jobs: DBOSClient | None = None) -> None:
        # jobs: arka plan koşusunu kuyruğa koyan istemci (yalnızca üretici; işçide gerekmez)
        self._sessions, self._jobs = sessions, jobs

    async def create(self, tenant_id: UUID, key_ref: str, key_alias: str | None, model: str, status: str,
                     input: dict) -> Run:
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(text(f"""
                INSERT INTO runs (tenant_id, key_ref, key_alias, model, status, input, channel, assistant_slug)
                VALUES (:t, :k, :a, :m, :st, CAST(:i AS jsonb), 'api', :slug) RETURNING {_COLS}"""),
                {"t": tenant_id, "k": key_ref, "a": key_alias, "m": model, "st": _TO_DB[status],
                 "slug": model.partition(":")[2].split("@")[0][:80] or None,
                 "i": json.dumps(input, ensure_ascii=False)})).one()
        return _run(row)

    async def get(self, tenant_id: UUID, run_id: UUID, key_ref: str) -> Run | None:
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(text(f"""
                SELECT {_COLS} FROM runs WHERE tenant_id = :t AND id = :id AND key_ref = :k"""),
                {"t": tenant_id, "id": run_id, "k": key_ref})).first()
        return _run(row) if row else None

    async def update(self, tenant_id: UUID, run_id: UUID, status: str, output: dict | None = None,
                     required_action: dict | None = None, error_code: str | None = None) -> Run:
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(text(f"""
                UPDATE runs SET status = :st, output = coalesce(CAST(:o AS jsonb), output),
                       required_action = CAST(:ra AS jsonb), error_code = coalesce(:e, error_code), {_CLEAR}
                 WHERE tenant_id = :t AND id = :id RETURNING {_COLS}"""),
                {"t": tenant_id, "id": run_id, "st": _TO_DB[status],
                 "o": json.dumps(output, ensure_ascii=False) if output is not None else None,
                 "ra": json.dumps(required_action, ensure_ascii=False) if required_action else None,
                 "e": error_code})).one()
        return _run(row)

    async def enqueue(self, tenant_id: UUID, run_id: UUID, key_ref: str, key_alias: str | None, model: str,
                      input: dict, key_sealed: str, files: dict[str, str]) -> Run:
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(text(f"""
                INSERT INTO runs (tenant_id, id, key_ref, key_alias, model, status, input, channel, assistant_slug,
                                  key_sealed, input_files)
                VALUES (:t, :id, :k, :a, :m, 'pending', CAST(:i AS jsonb), 'api', :slug, :ks, CAST(:f AS jsonb))
                RETURNING {_COLS}"""),
                {"t": tenant_id, "id": run_id, "k": key_ref, "a": key_alias, "m": model,
                 "slug": model.partition(":")[2].split("@")[0][:80] or None,
                 "i": json.dumps(input, ensure_ascii=False), "ks": key_sealed,
                 "f": json.dumps(files) if files else None})).one()
            await DbosJobs(s, self._client()).enqueue(run_job(tenant_id, run_id))
        return _run(row)

    async def requeue(self, tenant_id: UUID, run_id: UUID, action_id: UUID, key_sealed: str,
                      command: dict) -> Run | None:
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(text(f"""
                UPDATE runs SET status = 'pending', key_sealed = :ks, command = CAST(:c AS jsonb)
                 WHERE tenant_id = :t AND id = :id AND status = 'interrupted'
                   AND required_action -> 'action' ->> 'id' = :aid RETURNING {_COLS}"""),
                {"t": tenant_id, "id": run_id, "aid": str(action_id), "ks": key_sealed,
                 "c": json.dumps(command)})).first()
            if row is None:
                return None
            await DbosJobs(s, self._client()).enqueue(run_job(tenant_id, run_id, str(action_id)))
        return _run(row)

    async def claim(self, tenant_id: UUID, run_id: UUID) -> Claimed | None:
        """Tek işçi (DBOS işi tek yürütücüde): pending → running. Zaten running ise düşen işin kurtarılmasıdır."""
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(text(f"""
                WITH prev AS (SELECT id, status FROM runs WHERE tenant_id = :t AND id = :id FOR UPDATE)
                UPDATE runs r SET status = 'running' FROM prev
                 WHERE r.tenant_id = :t AND r.id = prev.id AND prev.status IN ('pending', 'running')
                   AND r.key_sealed IS NOT NULL
                RETURNING {", ".join("r." + c for c in _FIELDS)}, true AS durable, r.key_sealed, r.input_files,
                          r.command, prev.status = 'running' AS recovered"""),
                {"t": tenant_id, "id": run_id})).first()
        if row is None:
            return None
        return Claimed(_run(row), row.key_sealed, _json(row.input_files) or {}, _json(row.command),
                       bool(row.recovered))

    def _client(self) -> DBOSClient:
        if self._jobs is None:
            raise RuntimeError("koşu kuyruğu bağlanmadı (DbRunStore jobs)")
        return self._jobs

    async def status(self, tenant_id: UUID, run_id: UUID) -> str | None:
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(text("SELECT status, required_action FROM runs WHERE tenant_id = :t AND id = :id"),
                                   {"t": tenant_id, "id": run_id})).first()
        return api_status(row.status, _json(row.required_action)) if row else None

    async def file(self, tenant_id: UUID, run_id: UUID, file_id: UUID) -> tuple[str, str, str] | None:
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(text("""
                SELECT name, content_type, object_key FROM generated_files
                 WHERE tenant_id = :t AND id = :f AND run_id = :r AND expires_at > now()"""),
                {"t": tenant_id, "f": file_id, "r": run_id})).first()
        return (row.name, row.content_type, row.object_key) if row else None
