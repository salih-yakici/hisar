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
        assert (await PgAssistantRepository(s, acme["tenant"]).get(acme["assistant"])).allowed_groups == ("finans", "ik")
