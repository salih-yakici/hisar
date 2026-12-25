"""REST API bağlantıları (göç 0044, ADR-051): RLS + açık tenant_id (ANAYASA §7.1). Sır yalnızca şifreli yazılır."""
from __future__ import annotations

import json
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from modules.connections.contract import Health, HealthSource, HealthStatus
from modules.connections.domain import api_tools
from modules.connections.domain.api_tools import Operation
from modules.connections.ports import ApiConnectionInfo


def _json(v: Any) -> Any:
    """JSONB sütunu: psycopg çözülmüş değer ya da metin verir."""
    return json.loads(v) if isinstance(v, str | bytes | bytearray) else v


def _dump(v: Any) -> str | None:
    return json.dumps(v, ensure_ascii=False) if v is not None else None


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
                 "d": row["description"], "params": _dump(row["params"]), "body": _dump(row["body"]),
                 "br": row["body_required"], "k": row["kind"], "pos": i})

    async def get(self, connection_id: UUID) -> ApiConnectionInfo | None:
        row = (await self._s.execute(text("""
            SELECT connection_id, auth, auth_name, secret_enc IS NOT NULL AS has_secret, source, spec_title,
                   spec_version FROM api_connections WHERE tenant_id = :t AND connection_id = :c"""),
            {"t": self._t, "c": connection_id})).first()
        return ApiConnectionInfo(*row) if row else None

    async def operations(self, connection_id: UUID) -> list[Operation]:
        rows = await self._s.execute(text("""
            SELECT name, method, path, description, params, body, body_required, kind FROM api_operations
             WHERE tenant_id = :t AND connection_id = :c ORDER BY position, name"""),
            {"t": self._t, "c": connection_id})
        return [api_tools.from_row({**r, "params": _json(r["params"]), "body": _json(r["body"])})
                for r in rows.mappings()]

    async def operations_health(self, connection_id: UUID) -> dict[str, Health]:
        rows = await self._s.execute(text("""
            SELECT name, health, health_reason, health_latency_ms, health_checked_at, health_source FROM api_operations
             WHERE tenant_id = :t AND connection_id = :c"""), {"t": self._t, "c": connection_id})
        return {r.name: Health(HealthStatus(r.health), r.health_reason, r.health_latency_ms, r.health_checked_at,
                               HealthSource(r.health_source) if r.health_source else None) for r in rows}

    async def record_health(self, connection_id: UUID, seen: Operation, health: Health, *, every_s: int) -> bool:
        row = api_tools.to_row(seen)
        written = await self._s.execute(text("""
            UPDATE api_operations SET health = :h, health_reason = :r, health_latency_ms = :ms, health_source = :src,
                   health_checked_at = now()
             WHERE tenant_id = :t AND connection_id = :c AND name = :name AND method = :m AND path = :p
               AND params = CAST(:params AS jsonb) AND body IS NOT DISTINCT FROM CAST(:body AS jsonb)
               AND (health <> :h OR health_checked_at IS NULL
                    OR health_checked_at <= now() - make_interval(secs => :every))
            RETURNING name"""),
            {"t": self._t, "c": connection_id, "h": health.status, "r": health.reason, "ms": health.latency_ms,
             "src": health.source, "name": row["name"], "m": row["method"], "p": row["path"],
             "params": _dump(row["params"]), "body": _dump(row["body"]), "every": every_s})
        return written.first() is not None

    async def set_secret(self, connection_id: UUID, auth: str, auth_name: str | None, secret_enc: str | None) -> None:
        await self._s.execute(text("""
            UPDATE api_connections SET auth = :a, auth_name = :n, secret_enc = :s, updated_at = now()
             WHERE tenant_id = :t AND connection_id = :c"""),
            {"t": self._t, "c": connection_id, "a": auth, "n": auth_name, "s": secret_enc})
