"""Kurum fiyatı (göç 0018, ADR-030): uygulama rolü okur ama yazamaz (portal-api'de bir açık kurumun kendi indirimini
değiştiremez); yalnızca hisar_ops set_tenant_billing() ile yazar, denetim kaydı aynı işlemde; RLS kurumları ayırır."""
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from modules.platform.adapters.pg_billing import PgBillingRepository
from modules.platform.adapters.pg_ops import PgOpsDirectory
from modules.platform.domain.billing import Billing


async def test_only_ops_role_writes_billing_and_app_reads_own(app_engine, ops_engine, tenants):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    app = async_sessionmaker(app_engine, expire_on_commit=False)
    async with tenant_session(app, acme) as s:
        assert await PgBillingRepository(s, acme).get() == Billing()                       # satır yok: liste
        with pytest.raises(DBAPIError, match="permission denied"):
            await s.execute(text("INSERT INTO tenant_billing (tenant_id, price_factor) VALUES (:t, 0.1)"), {"t": acme})
    async with tenant_session(app, acme) as s:
        with pytest.raises(DBAPIError, match="permission denied"):
            await s.execute(text("SELECT set_tenant_billing(:t, 0.1, NULL, 'saldiri')"), {"t": acme})

    ops = PgOpsDirectory(ops_engine)
    await ops.set_billing(acme, Billing(0.8, 1000.0), "ops:test@hisar.test")
    async with tenant_session(app, acme) as s:
        assert await PgBillingRepository(s, acme).get() == Billing(0.8, 1000.0)
        audit = (await s.execute(text("SELECT detail->>'by' FROM audit_log WHERE tenant_id = :t "
                                      "AND action = 'tenant.billing_changed'"), {"t": acme})).scalars().all()
        assert audit == ["ops:test@hisar.test"]
    async with tenant_session(app, globex) as s:                                            # RLS
        assert await PgBillingRepository(s, globex).get() == Billing()
        assert (await s.execute(text("SELECT count(*) FROM tenant_billing"))).scalar() == 0
    stats = {r["tenant_id"]: r for r in await ops.stats()}
    assert float(stats[acme]["price_factor"]) == 0.8 and float(stats[globex]["price_factor"]) == 1.0
    with pytest.raises(DBAPIError):                                                         # CHECK
        await ops.set_billing(acme, Billing(0.0, None), "ops:test")
