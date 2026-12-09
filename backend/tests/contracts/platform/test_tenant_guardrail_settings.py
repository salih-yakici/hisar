"""platform sözleşmesi: kurumun koruma kuralı ayarı, kurum işlemi dışından (ADR-100, GS 1b; ANAYASA §9 sözleşme testi).

Sağlayıcı tarafı: `TenantGuardrailSettings` — gerçek (Postgres, `PgTenantGuardrailSettings`) ve sahte aynı testle:
kurumun kaydettiği ayar aynen döner; başka kurumun ayarı görünmez.

Kullanıcı tarafı — voice (görüşme sonucu): voice-worker metin alanlarını kurumun kurallarıyla maskeler; ayar yoksa
(None) koruma paketinin varsayılanıyla.
"""
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from modules.guard.contract import CustomRule, EntityRule
from modules.platform.adapters.pg_guardrails import PgGuardrailRepository
from modules.platform.adapters.pg_tenant_guardrail_settings import PgTenantGuardrailSettings
from modules.platform.contract import GuardrailSettings, TenantGuardrailSettings
from tests.contracts.platform.fakes import FakeTenantGuardrailSettings


class _Provider:
    def __init__(self, kind: str, app_engine) -> None:
        self.kind, self._fake = kind, FakeTenantGuardrailSettings()
        self._sessions = async_sessionmaker(app_engine, expire_on_commit=False) if kind == "postgres" else None

    def reader(self) -> TenantGuardrailSettings:
        return self._fake if self._sessions is None else PgTenantGuardrailSettings(self._sessions)

    async def save(self, tenant, settings: GuardrailSettings) -> None:
        if self._sessions is None:
            self._fake.saved[tenant] = settings
            return
        async with tenant_session(self._sessions, tenant) as s:
            await PgGuardrailRepository(s, tenant).save(settings, 1, None)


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


async def test_saved_settings_are_read_and_isolated(provider, tenant_ids):
    acme, globex = tenant_ids
    mine = GuardrailSettings(enabled=True, entities={"tckn": EntityRule(True, "MASK")},
                             custom=(CustomRule("pattern", "Kod", "AB-##", "MASK"),))
    await provider.save(acme, mine)
    reader = provider.reader()
    assert await reader.settings(acme) == mine
    theirs = await reader.settings(globex)
    assert theirs != mine                                                  # başka kurumun ayarı görünmez
    if provider.kind == "sahte":
        assert theirs is None                                              # ayarlanmamış kurum
