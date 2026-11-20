"""Asistana grup erişimi (göç 0060, AY): sütun varsayılanı boş (herkes), kiracı ayrımı RLS'te."""
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.resource_access import Grants
from modules.studio.adapters.pg_assistants import PgAssistantRepository


async def test_access_groups_storage_and_rls(app_engine, tenants):
    acme, globex = tenants["acme"], tenants["globex"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    async with tenant_session(sessions, acme["tenant"]) as s:
        repo = PgAssistantRepository(s, acme["tenant"])
        assert (await repo.get(acme["assistant"])).allowed_groups == ()            # göçle gelen asistan: herkese açık
        await repo.set_access(acme["assistant"], Grants(("finans", "ik")))
        assert (await repo.get(acme["assistant"])).allowed_groups == ("finans", "ik")
    async with tenant_session(sessions, globex["tenant"]) as s:                    # başka kiracı değiştiremez
        await PgAssistantRepository(s, globex["tenant"]).set_access(acme["assistant"], Grants())
    async with tenant_session(sessions, acme["tenant"]) as s:
        repo = PgAssistantRepository(s, acme["tenant"])
        assert (await repo.get(acme["assistant"])).allowed_groups == ("finans", "ik")
        await repo.set_access(acme["assistant"], Grants())                               # paylaşılan deneme verisi eski hâline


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
        await PgAssistantRepository(s, acme["tenant"]).set_access(acme["assistant"], Grants())
    before = await catalog.count_published(acme["tenant"])
    async with tenant_session(sessions, acme["tenant"]) as s:
        await PgAssistantRepository(s, acme["tenant"]).set_access(acme["assistant"], Grants(("finans",)))
    assert await catalog.count_published(acme["tenant"]) == before - 1
    async with tenant_session(sessions, acme["tenant"]) as s:
        await PgAssistantRepository(s, acme["tenant"]).set_access(acme["assistant"], Grants())


async def test_level_groups_stored_together_and_catalog_audience_is_their_union(app_engine, tenants):
    """YT3: dört kademe birlikte yazılır; harness kataloğunun kullanabilen grupları kademelerin birleşimi (görür /
    düzenler grubu da kullanır), kullanır boşken herkes."""
    from modules.studio.adapters.pg_assistant_catalog import PgAssistantCatalog

    acme = tenants["acme"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    catalog = PgAssistantCatalog(sessions)
    async with tenant_session(sessions, acme["tenant"]) as s:
        repo = PgAssistantRepository(s, acme["tenant"])
        await repo.set_access(acme["assistant"], Grants(("finans",), ("denetim",), ("finans/yonetim",), ("kurul",)))
        got = await repo.get(acme["assistant"])
        slug = got.slug
        assert (got.view_groups, got.edit_groups, got.delete_groups) == (("denetim",), ("finans/yonetim",),
                                                                         ("kurul",))
    stored = await catalog.get(acme["tenant"], slug, "draft")
    assert set(stored.allowed_groups) == {"finans", "denetim", "finans/yonetim", "kurul"}
    async with tenant_session(sessions, acme["tenant"]) as s:
        await PgAssistantRepository(s, acme["tenant"]).set_access(acme["assistant"], Grants((), ("denetim",)))
    assert (await catalog.get(acme["tenant"], slug, "draft")).allowed_groups == ()      # kullanır boş: herkes
    async with tenant_session(sessions, acme["tenant"]) as s:
        await PgAssistantRepository(s, acme["tenant"]).set_access(acme["assistant"], Grants())
