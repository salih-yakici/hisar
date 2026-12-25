"""ApiStore'un Postgres uygulaması (göç 0044): tenant_session (RLS) + açık tenant_id (ANAYASA §7.1). Sır yalnızca
bellekte çözülür (AES-GCM, bağlam bağlantı kimliği: bir bağlantının şifreli sırrı başkasına taşınamaz)."""
from __future__ import annotations

import json
from typing import Any
from uuid import UUID

from sqlalchemy import RowMapping, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.crypto import Crypto, CryptoError
from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from modules.connections.adapters.pg_api_connections import PgApiConnectionRepository
from modules.connections.contract import Health
from modules.connections.domain import api_tools
from modules.connections.domain.api_tools import Operation
from modules.connections.ports import ApiCall, ApiTarget

_ACTIVE = "c.status = 'approved' AND c.provision_status = 'ready' AS active"
_TARGET = text(f"""
    SELECT c.url, a.auth, a.auth_name, a.secret_enc, {_ACTIVE}
      FROM mcp_connections c JOIN api_connections a ON a.tenant_id = c.tenant_id AND a.connection_id = c.id
     WHERE c.tenant_id = :t AND c.id = :c AND c.kind = 'api'""")
_CALL = text(f"""
    SELECT c.url, a.auth, a.auth_name, a.secret_enc, {_ACTIVE},
           CASE o.kind WHEN 'read' THEN o.name = ANY(c.enabled_tools) WHEN 'write' THEN o.name = ANY(c.write_tools)
                       ELSE false END AS opened,
           o.name, o.method, o.path, o.description, o.params, o.body, o.body_required, o.kind
      FROM mcp_connections c JOIN api_connections a ON a.tenant_id = c.tenant_id AND a.connection_id = c.id
      JOIN api_operations o ON o.tenant_id = c.tenant_id AND o.connection_id = c.id
     WHERE c.tenant_id = :t AND c.id = :c AND c.kind = 'api' AND o.name = :n""")
_OPS = text("""
    SELECT name, method, path, description, params, body, body_required, kind FROM api_operations
     WHERE tenant_id = :t AND connection_id = :c ORDER BY position, name""")


def _json(v: Any) -> Any:
    """JSONB sütunu: psycopg çözülmüş değer ya da metin verir."""
    return json.loads(v) if isinstance(v, str | bytes | bytearray) else v


def _operation(r: RowMapping) -> Operation:
    return api_tools.from_row({**r, "params": _json(r["params"]), "body": _json(r["body"])})


class PgApiStore:
    def __init__(self, sessions: async_sessionmaker[AsyncSession], box: Crypto) -> None:
        self._sessions, self._box = sessions, box

    async def target(self, tenant_id: UUID, connection_id: UUID) -> ApiTarget | None:
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(_TARGET, {"t": tenant_id, "c": connection_id})).mappings().first()
        return await self._target(row, connection_id) if row else None

    async def _target(self, row: RowMapping, connection_id: UUID) -> ApiTarget:
        try:
            secret = await self._box.open(row["secret_enc"], str(connection_id)) if row["secret_enc"] else None
        except CryptoError:
            raise AppError("api_secret_unreadable", 500, "Bağlantının kimlik bilgisi çözülemedi") from None
        return ApiTarget(row["url"], row["auth"], row["auth_name"], secret, row["active"])

    async def call(self, tenant_id: UUID, connection_id: UUID, name: str) -> ApiCall | None:
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(_CALL, {"t": tenant_id, "c": connection_id, "n": name})).mappings().first()
        return ApiCall(await self._target(row, connection_id), _operation(row), row["opened"]) if row else None

    async def record_health(self, tenant_id: UUID, connection_id: UUID, seen: Operation, health: Health, *,
                            every_s: int) -> bool:
        async with tenant_session(self._sessions, tenant_id) as s:
            return await PgApiConnectionRepository(s, tenant_id).record_health(connection_id, seen, health,
                                                                               every_s=every_s)

    async def operations(self, tenant_id: UUID, connection_id: UUID) -> list[Operation]:
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = await s.execute(_OPS, {"t": tenant_id, "c": connection_id})
            return [_operation(r) for r in rows.mappings()]
