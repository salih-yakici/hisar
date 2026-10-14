"""RunStore'un Postgres uygulaması (göç 0055 `runs`, H20 adım 7): tenant_session (RLS) + açık tenant_id (ANAYASA §7.1).

Tabloda Agent Protocol durumları (pending, running, interrupted, success, error); çalıştırma API'sinin durum adları
(ADR-046, docs/03) burada eşlenir — dış sözleşme değişmez. Onayda duran ve iptal edilen ikisi de `interrupted`:
bekleyen işlem varsa `requires_action`, yoksa `cancelled`."""
from __future__ import annotations

import json
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from agent_service.domain.run import Run
from hisar_core.db import tenant_session

_COLS = ("id, tenant_id, key_ref, key_alias, model, status, input, output, required_action, error_code, created_at, "
         "updated_at")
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
               _json(r.output), required, r.error_code, r.created_at, r.updated_at)


class DbRunStore:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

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
                       required_action = CAST(:ra AS jsonb), error_code = coalesce(:e, error_code)
                 WHERE tenant_id = :t AND id = :id RETURNING {_COLS}"""),
                {"t": tenant_id, "id": run_id, "st": _TO_DB[status],
                 "o": json.dumps(output, ensure_ascii=False) if output is not None else None,
                 "ra": json.dumps(required_action, ensure_ascii=False) if required_action else None,
                 "e": error_code})).one()
        return _run(row)

    async def claim(self, tenant_id: UUID, run_id: UUID) -> Run | None:
        """Kuyruktaki çalıştırmayı tek bir işçiye ver (ADR-048): queued → running atomik; başkası aldıysa None."""
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(text(f"""
                UPDATE runs SET status = 'running'
                 WHERE tenant_id = :t AND id = :id AND status = 'pending' RETURNING {_COLS}"""),
                {"t": tenant_id, "id": run_id})).first()
        return _run(row) if row else None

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
