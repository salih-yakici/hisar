"""Kullanıcı ve asistan belleğinin portal görünümü (AM5, ADR-084): Store tablolarını SQL'den okur, düzeltir, siler.

Ad alanı biçimi paketin (`.` ile birleşik). Portal gömme yapmaz: düzeltilen notun vektörü silinir, `stale` işareti
konur; sahibinin sonraki koşusunda kendi anahtarıyla yeniden dizine girer (`long_memory`). Vektör FK ile birlikte gider.
"""
from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import affected, tenant_session
from modules.harness.ports import PREF_GENERAL_CHAT, PREF_OFF, PREF_REASONING, MemoryPreferences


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
        return (await affected(self._s, text("DELETE FROM store WHERE tenant_id = :t AND prefix LIKE :p"),
                                      {"t": self._t, "p": f"{root}.%"}))

    async def edit(self, prefix: str, key: str, note: str) -> int:
        done = (await affected(self._s, text("""
            UPDATE store SET value = value || CAST(:v AS jsonb), updated_at = now()
             WHERE tenant_id = :t AND prefix = :p AND key = :k"""),
            {"t": self._t, "p": prefix, "k": key, "v": json.dumps({"note": note, "stale": True})}))
        await self._s.execute(text("DELETE FROM store_vectors WHERE tenant_id = :t AND prefix = :p AND key = :k"),
                              {"t": self._t, "p": prefix, "k": key})
        return done

    async def forget(self, prefix: str, key: str | None = None) -> int:
        """Bir not (anahtar) ya da ad alanının tamamı."""
        return (await affected(self._s, text("""
            DELETE FROM store WHERE tenant_id = :t AND prefix = :p AND (CAST(:k AS text) IS NULL OR key = :k)"""),
            {"t": self._t, "p": prefix, "k": key}))

    async def preferences(self, prefix: str, key: str) -> MemoryPreferences:
        row = (await self._s.execute(text("""
            SELECT value ->> CAST(:off AS text) AS off, value ->> CAST(:general AS text) AS general_chat FROM store
             WHERE tenant_id = :t AND prefix = :p AND key = :k"""),
            {"t": self._t, "p": prefix, "k": key, "off": PREF_OFF, "general": PREF_GENERAL_CHAT})).first()
        if row is None:
            return MemoryPreferences()
        return MemoryPreferences(off=row.off == "true", general_chat=row.general_chat == "true")

    async def save_preferences(self, prefix: str, key: str, changes: Mapping[str, bool | str | None]) -> None:
        """Verilen alanlar kayda eklenir (`||`), öbür alanlar korunur."""
        await self._s.execute(text("""
            INSERT INTO store (prefix, key, value) VALUES (:p, :k, CAST(:v AS jsonb))
            ON CONFLICT (prefix, key) DO UPDATE SET value = store.value || EXCLUDED.value, updated_at = now()"""),
            {"p": prefix, "k": key, "v": json.dumps(dict(changes))})

    async def reasoning_preference(self, prefix: str, key: str) -> str | None:
        return (await self._s.execute(text("""
            SELECT value ->> CAST(:field AS text) FROM store WHERE tenant_id = :t AND prefix = :p AND key = :k"""),
            {"t": self._t, "p": prefix, "k": key, "field": PREF_REASONING})).scalar_one_or_none()


class PgSavedReasoning:
    """Koşu tarafı (agent-service, runs-worker): kiracı işleminde tek okuma, RLS altında."""

    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def __call__(self, tenant_id: UUID, prefix: str, key: str) -> str | None:
        async with tenant_session(self._sessions, tenant_id) as s:
            return await PgMemoryRepository(s, tenant_id).reasoning_preference(prefix, key)
