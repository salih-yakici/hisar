import json
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hisar_core.limits.catalog import KNOWN_KEYS, Limit


class PgLimitStore:
    """LimitStore'un Postgres uygulaması. Oturum tenant_session'dan gelir (RLS + açık filtre)."""

    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def overrides(self, tenant_id: UUID) -> dict[Limit, int]:
        rows = await self._s.execute(
            text("SELECT key, value FROM limits WHERE tenant_id = :t"), {"t": tenant_id}
        )
        # Katalogdan kaldırılmış eski anahtar varsa yok sayılır
        return {Limit(k): v for k, v in rows if k in KNOWN_KEYS}

    async def remove(self, tenant_id: UUID, limit: Limit, old: int, new: int, actor: str, reason: str) -> None:
        await self._s.execute(
            text("DELETE FROM limits WHERE tenant_id = :t AND key = :k"), {"t": tenant_id, "k": limit.value}
        )
        await self._audit(tenant_id, limit, {"old": old, "new": new, "by": actor, "reason": reason, "reset": True})

    async def save(self, tenant_id: UUID, limit: Limit, old: int, new: int, actor: str, reason: str) -> None:
        await self._s.execute(
            text("""
                INSERT INTO limits (tenant_id, key, value, updated_by)
                VALUES (:t, :k, :v, :a)
                ON CONFLICT (tenant_id, key)
                DO UPDATE SET value = EXCLUDED.value, updated_by = EXCLUDED.updated_by, updated_at = now()
            """),
            {"t": tenant_id, "k": limit.value, "v": new, "a": actor},
        )
        await self._audit(tenant_id, limit, {"old": old, "new": new, "by": actor, "reason": reason})

    async def _audit(self, tenant_id: UUID, limit: Limit, detail: dict[str, object]) -> None:
        await self._s.execute(
            text("""
                INSERT INTO audit_log (tenant_id, actor_type, action, resource, detail)
                VALUES (:t, 'system', 'limit.changed', :k, CAST(:d AS jsonb))
            """),
            {"t": tenant_id, "k": limit.value, "d": json.dumps(detail, ensure_ascii=False)},
        )
