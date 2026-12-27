"""REST API bağlantıları (göç 0044, ADR-051): RLS + açık tenant_id (ANAYASA §7.1). Sır yalnızca şifreli yazılır."""
from __future__ import annotations

import json
from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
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


_HEALTH = "health, health_reason, health_latency_ms, health_checked_at, health_source"
_FORGET = ("health = 'unknown', health_reason = NULL, health_latency_ms = NULL, health_checked_at = NULL, "
           "health_source = NULL")


def _health(r: Row[Any]) -> Health:
    return Health(HealthStatus(r.health), r.health_reason, r.health_latency_ms, r.health_checked_at,
                  HealthSource(r.health_source) if r.health_source else None)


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
        for op in operations:
            await self.add_operation(connection_id, op)

    def _params(self, connection_id: UUID, op: Operation) -> dict[str, Any]:
        row = api_tools.to_row(op)
        return {"t": self._t, "c": connection_id, "name": row["name"], "m": row["method"], "p": row["path"],
                "d": row["description"], "params": _dump(row["params"]), "body": _dump(row["body"]),
                "br": row["body_required"], "k": row["kind"]}

    async def add_operation(self, connection_id: UUID, op: Operation) -> None:
        await self._s.execute(text("""
            INSERT INTO api_operations (tenant_id, connection_id, name, method, path, description, params, body,
                                        body_required, kind, position)
            VALUES (:t, :c, :name, :m, :p, :d, CAST(:params AS jsonb), CAST(:body AS jsonb), :br, :k,
                    (SELECT coalesce(max(position), -1) + 1 FROM api_operations
                      WHERE tenant_id = :t AND connection_id = :c))"""), self._params(connection_id, op))

    async def replace_operation(self, connection_id: UUID, name: str, op: Operation, *, keep_health: bool) -> None:
        reset = "" if keep_health else f", {_FORGET}"
        await self._s.execute(text(f"""
            UPDATE api_operations SET name = :name, method = :m, path = :p, description = :d,
                   params = CAST(:params AS jsonb), body = CAST(:body AS jsonb), body_required = :br, kind = :k{reset}
             WHERE tenant_id = :t AND connection_id = :c AND name = :old"""),
            {**self._params(connection_id, op), "old": name})

    async def remove_operation(self, connection_id: UUID, name: str) -> None:
        await self._s.execute(text(
            "DELETE FROM api_operations WHERE tenant_id = :t AND connection_id = :c AND name = :n"),
            {"t": self._t, "c": connection_id, "n": name})

    async def retired_names(self, connection_id: UUID) -> tuple[str, ...]:
        names = (await self._s.execute(text(
            "SELECT retired_names FROM api_connections WHERE tenant_id = :t AND connection_id = :c"),
            {"t": self._t, "c": connection_id})).scalar_one_or_none()
        return tuple(names or ())

    async def retire_name(self, connection_id: UUID, name: str) -> None:
        await self._s.execute(text("""
            UPDATE api_connections SET retired_names = array_append(retired_names, :n), updated_at = now()
             WHERE tenant_id = :t AND connection_id = :c AND NOT (:n = ANY(retired_names))"""),
            {"t": self._t, "c": connection_id, "n": name})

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

    async def health_by_connection(self) -> dict[UUID, list[Health]]:
        rows = await self._s.execute(text(f"SELECT connection_id, {_HEALTH} FROM api_operations WHERE tenant_id = :t"),
                                     {"t": self._t})
        out: dict[UUID, list[Health]] = {}
        for r in rows:
            out.setdefault(r.connection_id, []).append(_health(r))
        return out

    async def operations_health(self, connection_id: UUID) -> dict[str, Health]:
        rows = await self._s.execute(text(
            f"SELECT name, {_HEALTH} FROM api_operations WHERE tenant_id = :t AND connection_id = :c"),
            {"t": self._t, "c": connection_id})
        return {r.name: _health(r) for r in rows}

    async def record_health(self, connection_id: UUID, seen: Operation, health: Health, *, every_s: int) -> bool:
        written = await self._s.execute(text("""
            UPDATE api_operations SET health = :h, health_reason = :r, health_latency_ms = :ms, health_source = :src,
                   health_checked_at = now()
             WHERE tenant_id = :t AND connection_id = :c AND name = :name AND method = :m AND path = :p
               AND params = CAST(:params AS jsonb) AND body IS NOT DISTINCT FROM CAST(:body AS jsonb)
               AND (health <> :h OR health_checked_at IS NULL
                    OR health_checked_at <= now() - make_interval(secs => :every))
            RETURNING name"""),
            {**self._params(connection_id, seen), "h": health.status, "r": health.reason, "ms": health.latency_ms,
             "src": health.source, "every": every_s})
        return written.first() is not None

    async def forget_auth_failure(self, connection_id: UUID) -> None:
        await self._s.execute(text(f"""
            UPDATE api_operations SET {_FORGET}
             WHERE tenant_id = :t AND connection_id = :c AND health = 'auth_failed'"""),
            {"t": self._t, "c": connection_id})

    async def set_secret(self, connection_id: UUID, auth: str, auth_name: str | None, secret_enc: str | None) -> None:
        await self._s.execute(text("""
            UPDATE api_connections SET auth = :a, auth_name = :n, secret_enc = :s, updated_at = now()
             WHERE tenant_id = :t AND connection_id = :c"""),
            {"t": self._t, "c": connection_id, "a": auth, "n": auth_name, "s": secret_enc})
