"""Web araması sayacı (WA, göç 0120 `web_search_usage`): kurum kilidiyle kesin ayırma (farklı asistanlarla eşzamanlı
da kurumun aylık toplamını aşmaz), RLS + FORCE ve çapraz kiracı, kurumun saat dilimindeki ay, sağlayıcı hatasında da
sayım, maskeleme hatasında sayım yok. İçerik sütunu yok. Gerçek Postgres; uygulama rolü."""
import asyncio
from datetime import UTC, date, datetime

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from modules.harness.adapters.pg_web_search_usage import PgWebSearchUsage
from modules.harness.domain.web_search import MaskingError, WebSearchError
from modules.harness.services.tenant_clock import TenantClockSource
from modules.harness.services.web_search_tool import WebSearchFailedError, WebSearchPorts, WebSearchTool
from modules.platform.adapters.pg_tenant_timezones import PgTenantTimezones

MONTH = date(2031, 1, 1)          # testlere özgü dönem: başka testlerin satırlarıyla karışmaz
CONCURRENT, LIMIT = 12, 5


async def _rows(sessions, tenant, month=MONTH):
    async with tenant_session(sessions, tenant) as s:
        return {r.assistant_slug: r.searches for r in (await s.execute(text(
            "SELECT assistant_slug, searches FROM web_search_usage WHERE tenant_id = :t AND period_start = :p"),
            {"t": tenant, "p": month})).all()}


async def _clear(owner_engine, tenant):
    """Uygulama rolü silemez (satırlar kurumla gider); temizlik sahip rolüyle, kurum bağlamında (FORCE)."""
    async with tenant_session(async_sessionmaker(owner_engine), tenant) as s:
        await s.execute(text("DELETE FROM web_search_usage WHERE tenant_id = :t"), {"t": tenant})


async def test_concurrent_reservations_by_different_assistants_never_exceed_the_tenant_limit(app_engine, owner_engine,
                                                                                             tenants):
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    usage, acme = PgWebSearchUsage(sessions), tenants["acme"]["tenant"]
    try:
        granted = await asyncio.gather(*(usage.reserve(acme, f"asistan-{i % 3}", MONTH, LIMIT)
                                         for i in range(CONCURRENT)))
        assert sum(granted) == LIMIT
        rows = await _rows(sessions, acme)
        assert sum(rows.values()) == LIMIT and len(rows) > 1                   # asistan başına döküm, kurum toplamı
        assert not await usage.reserve(acme, "asistan-yeni", MONTH, LIMIT)     # sınır kurum toplamına bakar
        assert await usage.reserve(acme, "asistan-yeni", MONTH, 0)             # 0 = sınırsız
    finally:
        await _clear(owner_engine, acme)


async def test_rows_are_isolated_by_rls_and_forced(app_engine, owner_engine, tenants):
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    usage = PgWebSearchUsage(sessions)
    try:
        await usage.reserve(acme, "a", MONTH, LIMIT)
        await usage.reserve(globex, "a", MONTH, LIMIT)
        assert await _rows(sessions, acme) == {"a": 1} and await _rows(sessions, globex) == {"a": 1}
        async with tenant_session(sessions, acme) as s:                       # açık süzgeç olmadan da yalnızca kendi
            assert (await s.execute(text("SELECT count(DISTINCT tenant_id) FROM web_search_usage"))).scalar() == 1
        async with app_engine.connect() as conn:                              # bağlamsız: sıfır satır
            assert (await conn.execute(text("SELECT count(*) FROM web_search_usage"))).scalar() == 0
        with pytest.raises(DBAPIError, match="row-level security"):
            async with tenant_session(sessions, acme) as s:
                await s.execute(text("INSERT INTO web_search_usage (tenant_id, period_start, assistant_slug, searches)"
                                     " VALUES (:t, :p, 'sizma', 1)"), {"t": globex, "p": MONTH})
        async with owner_engine.connect() as conn:
            row = (await conn.execute(text(
                "SELECT relrowsecurity, relforcerowsecurity FROM pg_class WHERE relname = 'web_search_usage'"))).one()
            columns = set((await conn.execute(text(
                "SELECT column_name FROM information_schema.columns WHERE table_name = 'web_search_usage'"))).scalars())
        assert row.relrowsecurity and row.relforcerowsecurity
        assert columns == {"tenant_id", "period_start", "assistant_slug", "searches", "updated_at"}   # içerik yok
    finally:
        await _clear(owner_engine, acme)
        await _clear(owner_engine, globex)


class Masker:
    def __init__(self, *, fail: bool = False):
        self.fail = fail

    async def mask(self, tenant_id, text):
        if self.fail:
            raise MaskingError("http_500")
        return text


class Web:
    def __init__(self, *, fail: bool = False):
        self.fail = fail

    async def search(self, query, count, timeout_s):
        if self.fail:
            raise WebSearchError("upstream", 503)
        return []


class Limits:
    async def get(self, tenant_id, limit):
        return LIMIT


async def _set_zone(owner_engine, tenant, zone):
    async with tenant_session(async_sessionmaker(owner_engine), tenant) as s:      # tenants da FORCE RLS
        assert (await s.execute(text("UPDATE tenants SET timezone = :z WHERE id = :t"),
                                {"z": zone, "t": tenant})).rowcount == 1


async def test_month_follows_the_tenant_timezone_and_provider_errors_still_count(app_engine, owner_engine, tenants):
    """2026-11-30 21:30 UTC: İstanbul'da aralık, Londra kurumunda kasım. Sağlayıcı hata verse de ayrılan arama sayılır;
    maskeleme hatasında ayırma yapılmaz."""
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    clock = TenantClockSource(lambda: datetime(2026, 11, 30, 21, 30, tzinfo=UTC), PgTenantTimezones(sessions))
    usage = PgWebSearchUsage(sessions)

    def tool(tenant, *, web_fails=False, mask_fails=False):
        return WebSearchTool(WebSearchPorts(Web(fail=web_fails), Masker(fail=mask_fails), usage), Limits(),
                             clock.local, tenant, "arastirma", 30)
    try:
        await _set_zone(owner_engine, acme, "Europe/Istanbul")
        await _set_zone(owner_engine, globex, "Europe/London")
        assert await tool(acme).run({"query": "x"}) and await tool(globex).run({"query": "x"})
        assert await _rows(sessions, acme, date(2026, 12, 1)) == {"arastirma": 1}
        assert await _rows(sessions, globex, date(2026, 11, 1)) == {"arastirma": 1}
        with pytest.raises(WebSearchFailedError):
            await tool(acme, web_fails=True).run({"query": "x"})
        assert await _rows(sessions, acme, date(2026, 12, 1)) == {"arastirma": 2}    # hata da sayıldı
        with pytest.raises(WebSearchFailedError):
            await tool(acme, mask_fails=True).run({"query": "x"})
        assert await _rows(sessions, acme, date(2026, 12, 1)) == {"arastirma": 2}    # maskesiz: ayırma yok
    finally:
        await _set_zone(owner_engine, acme, None)
        await _set_zone(owner_engine, globex, None)
        await _clear(owner_engine, acme)
        await _clear(owner_engine, globex)
