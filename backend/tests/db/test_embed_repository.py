"""PgEmbedRepository: varsayılan kapalı, üzerine yazar, kiracıya süzülü."""
from hisar_core.db import tenant_session
from modules.studio.adapters.pg_embeds import PgEmbedRepository
from modules.studio.contract import EmbedSettings


async def test_get_default_save_and_isolation(app_sessions, tenants):
    acme = tenants["acme"]
    async with tenant_session(app_sessions, acme["tenant"]) as s:
        repo = PgEmbedRepository(s, acme["tenant"])
        assert await repo.get(acme["assistant"]) == EmbedSettings(True, ("https://acme.test",))   # tohum
        new = EmbedSettings(True, ("https://ik.acme.test", "https://*.erp.acme.test"))
        await repo.save(acme["assistant"], new)
        assert await repo.get(acme["assistant"]) == new
    globex = tenants["globex"]
    async with tenant_session(app_sessions, globex["tenant"]) as s:
        repo = PgEmbedRepository(s, globex["tenant"])
        assert await repo.get(acme["assistant"]) == EmbedSettings()                   # başka kiracının asistanı: yok
        assert (await repo.get(globex["assistant"])).origins == ("https://globex.test",)
