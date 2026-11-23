"""Idempotency'nin Postgres uygulaması (`IdempotencyFor`: oturum + kiracı; ANAYASA §2 `idempotency_keys`, §5)."""
import json
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from hisar_core.db import affected
from hisar_core.errors import AppError

_TTL = "24 hours"


class PgIdempotency:
    """Önce ayır → dış çağrı → yanıt (docs/02 › Idempotency). Gizli değer saklanmaz."""

    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._tenant_id = session, tenant_id

    async def reserve(self, scope: str, key: str, request_hash: str) -> dict[str, Any] | None:
        params = {"t": self._tenant_id, "sc": scope, "k": key, "h": request_hash}
        await self._s.execute(text(f"""DELETE FROM idempotency_keys WHERE tenant_id = :t AND scope = :sc
                                       AND key = :k AND created_at < now() - interval '{_TTL}'"""), params)
        try:
            async with self._s.begin_nested():
                await self._s.execute(text("""INSERT INTO idempotency_keys (tenant_id, scope, key, request_hash)
                                              VALUES (:t, :sc, :k, :h)"""), params)
            return None
        except IntegrityError:
            pass
        row = (await self._s.execute(text("""SELECT request_hash, response FROM idempotency_keys
                                             WHERE tenant_id = :t AND scope = :sc AND key = :k"""), params)).one()
        if row.request_hash != request_hash:
            raise AppError("idempotency_key_reused", 422, "Bu Idempotency-Key farklı bir istekle kullanıldı")
        if row.response is None:
            raise AppError("idempotency_in_progress", 409, "Aynı istek hâlâ işleniyor")
        return row.response

    async def complete(self, scope: str, key: str, response: dict[str, Any]) -> None:
        await self._s.execute(text("""UPDATE idempotency_keys SET response = CAST(:r AS jsonb)
                                      WHERE tenant_id = :t AND scope = :sc AND key = :k"""),
                              {"t": self._tenant_id, "sc": scope, "k": key, "r": json.dumps(response, default=str)})

    async def release(self, scope: str, key: str) -> None:
        await self._s.execute(text("""DELETE FROM idempotency_keys
                                      WHERE tenant_id = :t AND scope = :sc AND key = :k AND response IS NULL"""),
                              {"t": self._tenant_id, "sc": scope, "k": key})

    async def purge_expired(self) -> int:
        """Süresi dolmuş anahtarlar (24 sa, docs/03); zamanlanmış iş (workflows/platform)."""
        return await affected(self._s, text(f"""DELETE FROM idempotency_keys
                                              WHERE tenant_id = :t AND created_at < now() - interval '{_TTL}'"""),
                                     {"t": self._tenant_id})
