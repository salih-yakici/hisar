"""ApiStore'un Postgres uygulaması (göç 0044): tenant_session (RLS) + açık tenant_id (ANAYASA §7.1). Sır yalnızca
bellekte çözülür (AES-GCM, bağlam bağlantı kimliği: bir bağlantının şifreli sırrı başkasına taşınamaz)."""
from __future__ import annotations

import json
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.crypto import Crypto, CryptoError
from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from modules.connections.domain import api_tools
from modules.connections.domain.api_tools import Operation
from modules.connections.ports import ApiTarget

_TARGET = text("""
    SELECT c.url, a.auth, a.auth_name, a.secret_enc
      FROM mcp_connections c JOIN api_connections a ON a.tenant_id = c.tenant_id AND a.connection_id = c.id
     WHERE c.tenant_id = :t AND c.id = :c AND c.kind = 'api'""")
_OPS = text("""
    SELECT name, method, path, description, params, body, body_required, kind FROM api_operations
     WHERE tenant_id = :t AND connection_id = :c ORDER BY position, name""")


def _json(v: Any) -> Any:
    """JSONB sütunu: psycopg çözülmüş değer ya da metin verir."""
    return json.loads(v) if isinstance(v, str | bytes | bytearray) else v


class PgApiStore:
    def __init__(self, sessions: async_sessionmaker[AsyncSession], box: Crypto) -> None:
        self._sessions, self._box = sessions, box

    async def target(self, tenant_id: UUID, connection_id: UUID) -> ApiTarget | None:
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(_TARGET, {"t": tenant_id, "c": connection_id})).first()
        if row is None:
            return None
        try:
            secret = await self._box.open(row.secret_enc, str(connection_id)) if row.secret_enc else None
        except CryptoError:
            raise AppError("api_secret_unreadable", 500, "Bağlantının kimlik bilgisi çözülemedi") from None
        return ApiTarget(row.url, row.auth, row.auth_name, secret)

    async def operations(self, tenant_id: UUID, connection_id: UUID) -> list[Operation]:
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = await s.execute(_OPS, {"t": tenant_id, "c": connection_id})
            return [api_tools.from_row({**r, "params": _json(r["params"]), "body": _json(r["body"])})
                    for r in rows.mappings()]
