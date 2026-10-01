import json
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


class PgAuditLog:
    """audit_log'a yalnızca ekler; hisar_app UPDATE/DELETE yetkisi zaten yok (docs/02)."""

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
