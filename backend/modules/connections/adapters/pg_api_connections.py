"""REST API bağlantıları (göç 0044, ADR-051): RLS + açık tenant_id (ANAYASA §7.1). Sır yalnızca şifreli yazılır."""
from __future__ import annotations

import json
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from modules.connections.domain import api_tools
from modules.connections.domain.api_tools import Operation


@dataclass(frozen=True)
class PgApiConnectionInfo:
    connection_id: UUID
    auth: str
    auth_name: str | None
    has_secret: bool
    source: str
    spec_title: str | None
    spec_version: str | None


def _json(v):
    return v if v is None or isinstance(v, dict | list) else json.loads(v)


class PgApiConnectionRepository:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def create(self, connection_id: UUID, auth: str, auth_name: str | None, secret_enc: str | None,
                     source: str, title: str | None, version: str | None, operations: list[Operation]) -> None:
        await self._s.execute(text("""
            INSERT INTO api_connections (tenant_id, connection_id, auth, auth_name, secret_enc, source, spec_title,
                                         spec_version)
            VALUES (:t, :c, :a, :n, :s, :src, :ti, :v)"""),
            {"t": self._t, "c": connection_id, "a": auth, "n": auth_name, "s": secret_enc, "src": source,
             "ti": title, "v": version})
        for i, op in enumerate(operations):
            row = api_tools.to_row(op)
            await self._s.execute(text("""
                INSERT INTO api_operations (tenant_id, connection_id, name, method, path, description, params, body,
                                            body_required, kind, position)
                VALUES (:t, :c, :name, :m, :p, :d, CAST(:params AS jsonb), CAST(:body AS jsonb), :br, :k, :pos)"""),
                {"t": self._t, "c": connection_id, "name": row["name"], "m": row["method"], "p": row["path"],
                 "d": row["description"], "params": json.dumps(row["params"], ensure_ascii=False),
                 "body": json.dumps(row["body"], ensure_ascii=False) if row["body"] is not None else None,
                 "br": row["body_required"], "k": row["kind"], "pos": i})

    async def get(self, connection_id: UUID) -> PgApiConnectionInfo | None:
        row = (await self._s.execute(text("""
            SELECT connection_id, auth, auth_name, secret_enc IS NOT NULL AS has_secret, source, spec_title,
                   spec_version FROM api_connections WHERE tenant_id = :t AND connection_id = :c"""),
            {"t": self._t, "c": connection_id})).first()
        return PgApiConnectionInfo(*row) if row else None

    async def operations(self, connection_id: UUID) -> list[Operation]:
        rows = await self._s.execute(text("""
            SELECT name, method, path, description, params, body, body_required, kind FROM api_operations
             WHERE tenant_id = :t AND connection_id = :c ORDER BY position, name"""),
            {"t": self._t, "c": connection_id})
        return [api_tools.from_row({**r._mapping, "params": _json(r.params), "body": _json(r.body)}) for r in rows]

    async def set_secret(self, connection_id: UUID, auth: str, auth_name: str | None, secret_enc: str | None) -> None:
        await self._s.execute(text("""
            UPDATE api_connections SET auth = :a, auth_name = :n, secret_enc = :s, updated_at = now()
             WHERE tenant_id = :t AND connection_id = :c"""),
            {"t": self._t, "c": connection_id, "a": auth, "n": auth_name, "s": secret_enc})
