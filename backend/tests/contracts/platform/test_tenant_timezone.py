"""platform sözleşmesi: kurumun saat dilimi (DZ3 A5, ANAYASA §7.15, §9 sözleşme testi).

Sağlayıcı tarafı: `TenantTimezones` (işlem dışı) ve `TenantAccount.timezone()` (kurum işleminde) — gerçek (Postgres)
ve sahte aynı testle: ayarlanmamış kurumda kurulum varsayılanı, ayarlanınca o ad, boşa dönünce yine varsayılan; başka
kurumun ayarı görünmez.

Kullanıcı tarafı — modüllerin dayandığı davranış:
- harness: görev cron'u ve günlük görev kotası kurumun dilimiyle (`TaskScheduler.create(..., timezone)`,
  `runs_today(timezone)`), ajan koşusunda bugün / saat aracı / aylık bütçe (`TenantTimezones`); dilim değişince cron
  kayıtları yeniden kurulur (`TaskFire.reschedule`).
- voice: görüşme günleri ve toplu işin gece penceresi (`window_start(..., timezone)`).
- portal görünümü: kişi bütçesinin ayı ve yoğunluk haritası (`TenantAccount.timezone()`).
Dönen değer her zaman `zoneinfo`'nun tanıdığı IANA adıdır.
"""
from datetime import UTC, datetime
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.config import get_settings
from hisar_core.db import tenant_session
from modules.platform.adapters.pg_tenant_timezones import PgTenantTimezones
from modules.platform.adapters.pg_tenants import PgTenantRepository
from modules.platform.contract import TenantTimezones
from modules.voice.domain.batches import window_start
from tests.contracts.platform.fakes import FakeTenantTimezones


class _Provider:
    """Sağlayıcı: kurumun dilimini yazar (platform içi) ve sözleşmeden okur."""

    def __init__(self, kind: str, app_engine) -> None:
        self.kind, self._fake = kind, FakeTenantTimezones()
        self._sessions = async_sessionmaker(app_engine, expire_on_commit=False) if kind == "postgres" else None

    def reader(self) -> TenantTimezones:
        return self._fake if self._sessions is None else PgTenantTimezones(self._sessions)

    async def set(self, tenant, name: str | None) -> None:
        if self._sessions is None:
            self._fake.zones[tenant] = name or ""
            return
        async with tenant_session(self._sessions, tenant) as s:
            await PgTenantRepository(s, tenant).set_timezone(name)

    async def in_transaction(self, tenant) -> str:
        if self._sessions is None:
            return await self._fake.timezone(tenant)
        async with tenant_session(self._sessions, tenant) as s:
            return await PgTenantRepository(s, tenant).timezone()


@pytest.fixture(params=["sahte", "postgres"])
def provider(request):
    if request.param == "sahte":
        return _Provider("sahte", None)
    return _Provider("postgres", request.getfixturevalue("app_engine"))


@pytest.fixture
def tenant_ids(provider, request):
    if provider.kind == "sahte":
        return uuid4(), uuid4()
    tenants = request.getfixturevalue("tenants")
    return tenants["acme"]["tenant"], tenants["globex"]["tenant"]


async def test_default_set_reset_and_isolation(provider, tenant_ids):
    acme, globex = tenant_ids
    reader, default = provider.reader(), get_settings().default_timezone
    try:
        assert await reader.timezone(acme) == default == await provider.in_transaction(acme)
        await provider.set(acme, "Asia/Tokyo")
        assert await reader.timezone(acme) == "Asia/Tokyo" == await provider.in_transaction(acme)
        assert await reader.timezone(globex) == default                    # başka kurumun ayarı görünmez
        ZoneInfo(await reader.timezone(acme))                              # kullanıcılar ZoneInfo'ya verir
    finally:
        await provider.set(acme, None)
    assert await reader.timezone(acme) == default


async def test_consumers_compute_with_the_tenant_zone(provider, tenant_ids):
    """voice: gece penceresi kurumun saatiyle (aynı UTC anında Tokyo'da pencere açık, İstanbul'da kapalı)."""
    acme, _ = tenant_ids
    reader = provider.reader()
    now = datetime(2026, 11, 9, 13, 30, tzinfo=UTC)           # Tokyo 22:30, İstanbul 16:30
    try:
        await provider.set(acme, "Asia/Tokyo")
        assert window_start(now, 22, 6, await reader.timezone(acme)) is None
        await provider.set(acme, "Europe/Istanbul")
        assert window_start(now, 22, 6, await reader.timezone(acme)) is not None
    finally:
        await provider.set(acme, None)
