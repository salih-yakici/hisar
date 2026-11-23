"""Kurum SSO'su (göç 0025, ADR-034): kurum ayrımı (RLS), alan adı kurumlar arası tekil, onayla sır silinir,
operatör kuyruğu sır döndürmez ve yalnızca hisar_ops çağırır, hisar_ro tabloyu okuyamaz."""
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from modules.platform.adapters.pg_ops import PgOpsDirectory
from modules.platform.adapters.pg_sso import PgSsoRepository
from modules.platform.domain.sso import SsoStatus, clean_draft


def _draft(domain: str):
    return clean_draft(protocol="oidc", provider="entra",
                       metadata_url="https://login.microsoftonline.com/x/v2.0/.well-known/openid-configuration",
                       client_id="app", client_secret="gizli", domain=domain, email_claim=None, group_claim=None,
                       had_secret=False)


async def test_sso_lifecycle_isolation_and_queue(app_engine, ops_engine, tenants):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    async with tenant_session(sessions, acme) as s:
        repo = PgSsoRepository(s, acme)
        cfg = await repo.save_draft(_draft("sso-acme.com.tr"))
        assert cfg.has_secret and not cfg.domain_verified and cfg.status is SsoStatus.DRAFT
        await repo.mark_verified()
        token = cfg.domain_token
        cfg = await repo.save_draft(_draft("sso-acme.com.tr"))           # aynı alan: kanıt korunur
        assert cfg.domain_verified and cfg.domain_token == token
        await repo.submit("sahip@sso-acme.com.tr")
    async with tenant_session(sessions, globex) as s:
        assert await PgSsoRepository(s, globex).get() is None             # RLS: başka kurumun satırı görünmez
        with pytest.raises(AppError) as e:
            await PgSsoRepository(s, globex).save_draft(_draft("sso-acme.com.tr"))
        assert e.value.code == "sso_domain_taken"

    queue = {r["tenant_id"]: r for r in await PgOpsDirectory(ops_engine).sso_queue()}
    assert queue[acme]["status"] == "submitted" and "client_secret" not in queue[acme]
    assert globex not in queue

    async with tenant_session(sessions, acme) as s:
        repo = PgSsoRepository(s, acme)
        assert await repo.secret() == "gizli"
        await repo.review(approved=True, actor="ops:x", note=None)
        cfg = await repo.get()
        assert cfg.live and not cfg.has_secret and await repo.secret() is None
        await s.execute(text("""UPDATE tenant_sso SET group_map = '{"Finans": "finans"}'::jsonb"""))
        assert await repo.legacy_group_map() == {"Finans": "finans"}        # geçiş (ANAYASA §15.30)
        await repo.clear_legacy_group_map()
        assert await repo.legacy_group_map() == {}
        await repo.delete()


async def test_sso_table_and_queue_closed_to_other_roles(app_engine, ro_engine):
    with pytest.raises(DBAPIError, match="permission denied"):
        async with ro_engine.connect() as conn:
            await conn.execute(text("SELECT client_secret FROM tenant_sso"))
    with pytest.raises(DBAPIError, match="permission denied"):
        async with app_engine.connect() as conn:
            await conn.execute(text("SELECT * FROM tenant_sso_queue()"))
