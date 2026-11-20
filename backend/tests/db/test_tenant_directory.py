"""Kiracılar arası dizin (ADR-014): izdüşüm doğru, uygulama yalnızca dar fonksiyonlarla görür."""
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session


async def test_app_cannot_read_directory(app_engine, tenants):
    with pytest.raises(DBAPIError, match="permission denied"):
        async with app_engine.connect() as conn:
            await conn.execute(text("SELECT * FROM tenant_directory"))


async def test_app_cannot_write_directory(app_engine, tenants):
    with pytest.raises(DBAPIError, match="permission denied"):
        async with app_engine.begin() as conn:
            await conn.execute(text("UPDATE tenant_directory SET status = 'active'"))


async def test_trigger_projects_inserts_and_updates(app_sessions, app_engine, tenants):
    tid = uuid.uuid4()
    async with tenant_session(app_sessions, tid) as s:
        await s.execute(text(
            "INSERT INTO tenants (id, name, slug, requested_by) VALUES (:t, 'Dizin AŞ', 'dizin', 'kc-sub-1')"
        ), {"t": tid})

    async with app_engine.connect() as conn:
        row = (await conn.execute(text("SELECT * FROM signup_for_subject('kc-sub-1')"))).one()
        assert (row.tenant_id, row.slug, row.status) == (tid, "dizin", "pending_approval")
        alias = (await conn.execute(text("SELECT * FROM tenant_for_org_alias('dizin')"))).one()
        assert (alias.tenant_id, alias.status) == (tid, "pending_approval")
        before = (await conn.execute(text("SELECT active_tenant_count()"))).scalar()

    async with tenant_session(app_sessions, tid) as s:                   # operatör akışı: geçerli geçişler (0016)
        for sql in ("UPDATE tenants SET status = 'provisioning' WHERE id = :t",
                    "UPDATE tenants SET litellm_team_id = 'team-x' WHERE id = :t",
                    "UPDATE tenants SET status = 'active' WHERE id = :t"):
            await s.execute(text(sql), {"t": tid})

    async with app_engine.connect() as conn:
        assert (await conn.execute(text("SELECT active_tenant_count()"))).scalar() == before + 1
        assert (await conn.execute(text("SELECT * FROM tenant_for_org_alias('dizin')"))).one().status == "active"
        # onaydan sonra da görünür: portal "yeniden giriş" diyebilsin (docs/03)
        assert (await conn.execute(text("SELECT * FROM signup_for_subject('kc-sub-1')"))).one().status == "active"


async def test_functions_reveal_nothing_for_unknown(app_engine, tenants):
    async with app_engine.connect() as conn:
        assert (await conn.execute(text("SELECT * FROM tenant_for_org_alias('yok-boyle')"))).first() is None
        assert (await conn.execute(text("SELECT * FROM signup_for_subject('yok')"))).first() is None


async def test_slug_unique_across_tenants_despite_rls(app_sessions, tenants):
    """RLS diğer kiracıyı gizler ama benzersizlik kısıtı yine de çakışmayı yakalar."""
    with pytest.raises(DBAPIError, match="unique"):
        tid = uuid.uuid4()
        async with tenant_session(app_sessions, tid) as s:
            await s.execute(text("INSERT INTO tenants (id, name, slug) VALUES (:t, 'X', 'acme')"), {"t": tid})


async def test_invalid_status_rejected(owner_engine, tenants):
    with pytest.raises(DBAPIError, match="tenants_status_check"):                 # sahip rolü de geçemez
        async with tenant_session(async_sessionmaker(owner_engine), tenants["acme"]["tenant"]) as s:
            await s.execute(text("UPDATE tenants SET status = 'hayalet'"))
