"""connections'ın şifreli kayıtları (SG F1.7, `make crypto-rewrap`): REST API sırrı, OAuth istemci sırrı ve açılış
süresince MCP kurum kimliği sırrı (DZ3 A3), anahtar `api-secrets`. Kurum bağlamında (RLS); değer dönmez, yalnızca
sayılar."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.crypto import TransitCrypto, is_current, rewrap_value
from hisar_core.db import tenant_session

_API = text("SELECT connection_id AS id, secret_enc AS v FROM api_connections "
            "WHERE tenant_id = :t AND secret_enc IS NOT NULL")
_API_SET = text("UPDATE api_connections SET secret_enc = :v WHERE tenant_id = :t AND connection_id = :i")
_OAUTH = text("SELECT connection_id AS id, client_secret_enc AS v FROM mcp_oauth_clients "
              "WHERE tenant_id = :t AND client_secret_enc IS NOT NULL")
_OAUTH_SET = text("UPDATE mcp_oauth_clients SET client_secret_enc = :v WHERE tenant_id = :t AND connection_id = :i")
_MCP = text("SELECT id, secret_enc AS v FROM mcp_connections WHERE tenant_id = :t AND secret_enc IS NOT NULL")
_MCP_SET = text("UPDATE mcp_connections SET secret_enc = :v WHERE tenant_id = :t AND id = :i")


async def rewrap(sessions: async_sessionmaker[AsyncSession], tenant_id: UUID, crypto: TransitCrypto,
                 check: bool) -> tuple[int, int]:  # noqa: FBT001 DZ2 taban (ADR-094)
    """(güncel biçimde olmayan, çevrilen)."""
    left = done = 0
    for select, update, context in ((_API, _API_SET, "{id}"), (_OAUTH, _OAUTH_SET, "oauth:{id}"),
                                    (_MCP, _MCP_SET, "mcp:{id}")):
        async with tenant_session(sessions, tenant_id) as s:
            rows = (await s.execute(select, {"t": tenant_id})).all()
        left += sum(not is_current(r.v) for r in rows)
        if check:
            continue
        for r in rows:
            new = await rewrap_value(crypto, r.v, context.format(id=r.id))
            if new is not None:
                async with tenant_session(sessions, tenant_id) as s:
                    await s.execute(update, {"v": new, "t": tenant_id, "i": r.id})
                done += 1
    return (left if check else 0), done
