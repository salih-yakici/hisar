"""Asistana grup erişimi (göç 0060, AY): sütun varsayılanı boş (herkes), kiracı ayrımı RLS'te."""
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from modules.studio.adapters.pg_assistants import PgAssistantRepository


async def test_access_groups_storage_and_rls(app_engine, tenants):
    acme, globex = tenants["acme"], tenants["globex"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    async with tenant_session(sessions, acme["tenant"]) as s:
        repo = PgAssistantRepository(s, acme["tenant"])
        assert (await repo.get(acme["assistant"])).allowed_groups == ()            # göçle gelen asistan: herkese açık
        await repo.set_access(acme["assistant"], ("finans", "ik"))
        assert (await repo.get(acme["assistant"])).allowed_groups == ("finans", "ik")
    async with tenant_session(sessions, globex["tenant"]) as s:                    # başka kiracı değiştiremez
        await PgAssistantRepository(s, globex["tenant"]).set_access(acme["assistant"], ())
    async with tenant_session(sessions, acme["tenant"]) as s:
        repo = PgAssistantRepository(s, acme["tenant"])
        assert (await repo.get(acme["assistant"])).allowed_groups == ("finans", "ik")
        await repo.set_access(acme["assistant"], ())                               # paylaşılan deneme verisi eski hâline


async def test_restricted_assistant_hidden_from_api_listing(app_engine, owner_engine, tenants):
    """Agent Protocol listesi (API anahtarı) gruba kısıtlı asistanı göstermez (K1 a)."""
    from sqlalchemy import text

    from modules.studio.adapters.pg_assistant_catalog import PgAssistantCatalog

    acme = tenants["acme"]
    async with owner_engine.begin() as c:                                         # yayında say (sürüm satırı gerekmez)
        await c.execute(text("UPDATE assistants SET published_version = 1 WHERE id = :a"), {"a": acme["assistant"]})
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    catalog = PgAssistantCatalog(sessions)
    async with tenant_session(sessions, acme["tenant"]) as s:                     # başka testten bağımsız: açık başla
        await PgAssistantRepository(s, acme["tenant"]).set_access(acme["assistant"], ())
    before = await catalog.count_published(acme["tenant"])
    async with tenant_session(sessions, acme["tenant"]) as s:
        await PgAssistantRepository(s, acme["tenant"]).set_access(acme["assistant"], ("finans",))
    assert await catalog.count_published(acme["tenant"]) == before - 1
    async with tenant_session(sessions, acme["tenant"]) as s:
        await PgAssistantRepository(s, acme["tenant"]).set_access(acme["assistant"], ())
