import json
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from modules.platform.domain.access_history import AuditRow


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

    async def history(self, actions: tuple[str, ...], *, user: UUID | None = None, names: tuple[str, ...] = (),
                      since: datetime | None = None, before: int | None = None, limit: int = 50) -> list[AuditRow]:
        rows = await self._s.execute(
            text("""SELECT id, created_at, action, user_id, resource, detail FROM audit_log
                     WHERE tenant_id = :t AND action = ANY(CAST(:acts AS text[]))
                       AND (CAST(:u AS text) IS NULL OR resource = CAST(:u AS text)
                            OR detail->>'user' = CAST(:u AS text))
                       AND (cardinality(CAST(:names AS text[])) = 0 OR resource = ANY(CAST(:names AS text[]))
                            OR detail->>'via' = ANY(CAST(:names AS text[])))
                       AND (CAST(:since AS timestamptz) IS NULL OR created_at >= CAST(:since AS timestamptz))
                       AND (CAST(:before AS bigint) IS NULL OR id < CAST(:before AS bigint))
                     ORDER BY id DESC LIMIT :n"""),
            {"t": self._tenant_id, "acts": list(actions), "u": str(user) if user else None, "names": list(names),
             "since": since, "before": before, "n": limit},
        )
        return [AuditRow(r.id, r.created_at, r.action, r.user_id, r.resource, r.detail or {}) for r in rows]
