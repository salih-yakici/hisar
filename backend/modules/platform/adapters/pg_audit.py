import json
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


class PgAuditLog:
    """AuditLog'un Postgres uygulaması (`AuditLogFor`: oturum + kiracı). audit_log'a yalnızca ekler; hisar_app
    UPDATE/DELETE yetkisi zaten yok (docs/02). `recent` portal'ın genel bakış ekranı içindir."""

    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._tenant_id = session, tenant_id

    async def append(self, action: str, resource: str | None = None, detail: dict[str, Any] | None = None,
                     actor_type: str = "system", user_id: UUID | None = None) -> None:
        await self._s.execute(
            text("""INSERT INTO audit_log (tenant_id, user_id, actor_type, action, resource, detail)
                    VALUES (:t, :u, :a, :act, :r, CAST(:d AS jsonb))"""),
            {"t": self._tenant_id, "u": user_id, "a": actor_type, "act": action, "r": resource,
             "d": json.dumps(detail or {}, ensure_ascii=False)},
        )

    async def recent(self, limit: int, exclude_prefixes: tuple[str, ...] = ()) -> list[tuple[str, datetime]]:
        """Son olaylar: yalnızca eylem ve zaman (ayrıntı, kişi kimliği dönmez)."""
        rows = await self._s.execute(
            text("""SELECT action, created_at FROM audit_log
                     WHERE tenant_id = :t AND NOT (action LIKE ANY(CAST(:ex AS text[])))
                     ORDER BY created_at DESC LIMIT :n"""),
            {"t": self._tenant_id, "ex": [f"{p}%" for p in exclude_prefixes] or ["\x00%"], "n": limit},
        )
        return [(r.action, r.created_at) for r in rows]
