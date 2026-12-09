"""platform sözleşmesi (ANAYASA §9 sözleşme testi; HS adım 1).

Kullanıcı tarafı — modüllerin dayandığı davranış:
- AuditLog (harness, knowledge, connections, studio): kayıt çağıranın transaction'ında yazılır, işlem geri alınırsa kayıt
  da yoktur; başka kiracı göremez (RLS).
- TenantLimits (harness, knowledge, connections): `get` ile `effective` aynı değeri verir.
- TenantGuard (harness): bilinen kiracıda (durum, takım), bilinmeyende None. Ters arama (guard, KS): takım → kurum,
  tanınmayan takım None.
- TenantDirectory (knowledge, conversations, sandbox, harness saklama işleri): etkin kiracı listede.
"""
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.config import get_settings
from hisar_core.db import tenant_session
from hisar_core.limits import Limit, load_defaults
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.adapters.pg_directory import PgTenantIds
from modules.platform.adapters.pg_limits import PgTenantLimits
from modules.platform.adapters.pg_tenant_guard import PgTenantGuard
from modules.platform.contract import AuditLog, AuditLogFor, TenantDirectory, TenantGuard, TenantLimits

DEFAULTS = load_defaults(get_settings().limits_file)


async def _actions(sessions, tenant, resource) -> list[str]:
    async with tenant_session(sessions, tenant) as s:
        return list((await s.execute(text("SELECT action FROM audit_log WHERE tenant_id = :t AND resource = :r"),
                                     {"t": tenant, "r": resource})).scalars())


async def test_audit_is_written_with_the_callers_transaction(app_engine, tenants):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    audit: AuditLogFor = PgAuditLog
    kept, dropped = f"sozlesme-{uuid.uuid4()}", f"sozlesme-{uuid.uuid4()}"
    async with tenant_session(sessions, acme) as s:
        log: AuditLog = audit(s, acme)
        await log.append("contract.test", kept, {"n": 1})
    with pytest.raises(RuntimeError):
        async with tenant_session(sessions, acme) as s:
            await audit(s, acme).append("contract.test", dropped)
            raise RuntimeError("geri al")
    assert await _actions(sessions, acme, kept) == ["contract.test"]
    assert await _actions(sessions, acme, dropped) == []                 # işlemle birlikte geri alındı
    assert await _actions(sessions, globex, kept) == []                  # başka kiracı görmez


async def test_limits_guard_and_directory(app_engine, owner_engine, tenants):
    acme = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    limits: TenantLimits = PgTenantLimits(sessions, DEFAULTS)
    effective = await limits.effective(acme)
    assert await limits.get(acme, Limit.CHUNKS_PER_TENANT) == effective[Limit.CHUNKS_PER_TENANT]
    guard: TenantGuard = PgTenantGuard(sessions)
    status, _team = await guard.binding(acme)
    assert status and await guard.binding(uuid.uuid4()) is None
    async with tenant_session(async_sessionmaker(owner_engine), acme) as s:
        await s.execute(text("UPDATE tenants SET status = 'active' WHERE id = :t"), {"t": acme})
    directory: TenantDirectory = PgTenantIds(sessions)
    assert acme in await directory.tenant_ids()


async def test_tenant_of_team_resolves_only_known_teams(app_engine, owner_engine, tenants):
    """KS: geçit koruma ucu kurumu takımdan bulur; başka kurumun takımı başka kurumu döner, tanınmayan takım None.
    Oturum kurumlarının takımı test sonunda eski değerine döner."""
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    teams = {acme: f"takim-{uuid.uuid4().hex[:8]}", globex: f"takim-{uuid.uuid4().hex[:8]}"}
    owner = async_sessionmaker(owner_engine)
    before = {}
    for tenant, team in teams.items():
        async with tenant_session(owner, tenant) as s:
            before[tenant] = (await s.execute(text("SELECT status, litellm_team_id FROM tenants WHERE id = :t"),
                                              {"t": tenant})).one()
            await s.execute(text("UPDATE tenants SET status = 'active', litellm_team_id = :m WHERE id = :t"),
                            {"t": tenant, "m": team})
    try:
        guard: TenantGuard = PgTenantGuard(async_sessionmaker(app_engine, expire_on_commit=False))
        assert await guard.tenant_of_team(teams[acme]) == acme
        assert await guard.tenant_of_team(teams[globex]) == globex
        assert await guard.tenant_of_team("bilinmeyen-takim") is None
    finally:
        for tenant, (status, team) in before.items():
            async with tenant_session(owner, tenant) as s:
                await s.execute(text("UPDATE tenants SET status = :s, litellm_team_id = :m WHERE id = :t"),
                                {"t": tenant, "s": status, "m": team})
