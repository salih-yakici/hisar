"""`WebSearchUsage`'ın Postgres uygulaması (WA, göç 0120 `web_search_usage`): tenant_session (RLS) + açık tenant_id
(ANAYASA §7.1). İçerik yok: kurum, ay, asistan kısa adı, sayı.

Ayırma kurum başına işlem kilidiyle (`pg_advisory_xact_lock`) sıralanır: farklı asistanların eşzamanlı aramaları da
kurumun aylık toplamını aşamaz. Kilit iki anahtarlı biçimdedir (sınıf, kurum özeti); tek anahtarlı kilitlerle
(`pg_ops` hazırlık kilidi, DBOS göç kilidi, `voice_batches`) Postgres'te ayrı anahtar uzayıdır, çakışmaz (docs/07).
"""
from __future__ import annotations

from datetime import date
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session

LOCK_CLASS = 107_001            # iki anahtarlı danışma kilidinin sınıfı (ADR-107); ikinci anahtar hashtext(kurum)
SLUG_MAX = 120
_LOCK = text("SELECT pg_advisory_xact_lock(CAST(:c AS integer), hashtext(CAST(:t AS text)))")
_USED = text("SELECT coalesce(sum(searches), 0) FROM web_search_usage WHERE tenant_id = :t AND period_start = :p")
_COUNT = text("""
    INSERT INTO web_search_usage (tenant_id, period_start, assistant_slug, searches) VALUES (:t, :p, :s, 1)
    ON CONFLICT (tenant_id, period_start, assistant_slug)
    DO UPDATE SET searches = web_search_usage.searches + 1, updated_at = now()
""")


class PgWebSearchUsage:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def reserve(self, tenant_id: UUID, assistant_slug: str, month: date, monthly_limit: int) -> bool:
        params = {"t": tenant_id, "p": month, "s": assistant_slug[:SLUG_MAX]}
        async with tenant_session(self._sessions, tenant_id) as s:
            await s.execute(_LOCK, {"c": LOCK_CLASS, "t": str(tenant_id)})
            if monthly_limit > 0 and int((await s.execute(_USED, params)).scalar_one()) >= monthly_limit:
                return False
            await s.execute(_COUNT, params)
        return True
