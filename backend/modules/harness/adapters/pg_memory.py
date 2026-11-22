"""Kullanıcı ve asistan belleğinin portal görünümü (AM5, ADR-084): Store tablolarını SQL'den okur, düzeltir, siler.

Ad alanı biçimi paketin (`.` ile birleşik). Portal gömme yapmaz: düzeltilen notun vektörü silinir, `stale` işareti
konur; sahibinin sonraki koşusunda kendi anahtarıyla yeniden dizine girer (`long_memory`). Vektör FK ile birlikte gider.
"""
from __future__ import annotations

import json
from datetime import datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


class PgMemoryRepository:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def notes(self, prefix: str, limit: int) -> list[tuple[str, str, datetime]]:
        rows = await self._s.execute(text("""
            SELECT key, value ->> 'note' AS note, updated_at FROM store
             WHERE tenant_id = :t AND prefix = :p AND (expires_at IS NULL OR expires_at > now())
             ORDER BY updated_at DESC LIMIT :n"""), {"t": self._t, "p": prefix, "n": limit})
        return [(r.key, r.note or "", r.updated_at) for r in rows]

    async def notes_under(self, root: str, limit: int) -> list[tuple[str, str, str, datetime, str]]:
        """Kökün altındaki bütün ad alanları: (ad alanının kökten sonrası, anahtar, not, zaman, asistan adı)."""
        rows = await self._s.execute(text("""
            SELECT prefix, key, value ->> 'note' AS note, updated_at, value ->> 'assistant' AS assistant FROM store
             WHERE tenant_id = :t AND prefix LIKE :p AND (expires_at IS NULL OR expires_at > now())
             ORDER BY updated_at DESC LIMIT :n"""), {"t": self._t, "p": f"{root}.%", "n": limit})
        return [(r.prefix.removeprefix(f"{root}."), r.key, r.note or "", r.updated_at, r.assistant or "") for r in rows]

    async def forget_under(self, root: str) -> int:
        return (await self._s.execute(text("DELETE FROM store WHERE tenant_id = :t AND prefix LIKE :p"),
                                      {"t": self._t, "p": f"{root}.%"})).rowcount

    async def edit(self, prefix: str, key: str, note: str) -> int:
        done = (await self._s.execute(text("""
            UPDATE store SET value = value || CAST(:v AS jsonb), updated_at = now()
             WHERE tenant_id = :t AND prefix = :p AND key = :k"""),
            {"t": self._t, "p": prefix, "k": key, "v": json.dumps({"note": note, "stale": True})})).rowcount
        await self._s.execute(text("DELETE FROM store_vectors WHERE tenant_id = :t AND prefix = :p AND key = :k"),
                              {"t": self._t, "p": prefix, "k": key})
        return done

    async def forget(self, prefix: str, key: str | None = None) -> int:
        """Bir not (anahtar) ya da ad alanının tamamı."""
        return (await self._s.execute(text("""
            DELETE FROM store WHERE tenant_id = :t AND prefix = :p AND (CAST(:k AS text) IS NULL OR key = :k)"""),
            {"t": self._t, "p": prefix, "k": key})).rowcount

    async def is_off(self, prefix: str, key: str) -> bool:
        row = (await self._s.execute(text("""
            SELECT value ->> 'off' AS off FROM store WHERE tenant_id = :t AND prefix = :p AND key = :k"""),
            {"t": self._t, "p": prefix, "k": key})).first()
        return row is not None and row.off == "true"

    async def set_off(self, prefix: str, key: str, off: bool) -> None:  # noqa: FBT001 DZ2 taban (ADR-094)
        await self._s.execute(text("""
            INSERT INTO store (prefix, key, value) VALUES (:p, :k, CAST(:v AS jsonb))
            ON CONFLICT (prefix, key) DO UPDATE SET value = EXCLUDED.value, updated_at = now()"""),
            {"p": prefix, "k": key, "v": json.dumps({"off": off})})
