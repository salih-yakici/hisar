"""platform `audit_append_ops` (göç 0117, TEL adım 2a): yalnızca izinli eylem, kurum yoksa P0002, yalnızca verilen
kuruma yazar (FORCE RLS `WITH CHECK`), önceki kurum bağlamını geri yükler. Sahip rol (`hisar_owner`) çağırır: çalışma
zamanı rollerinin çağıramaması adım 4'ün EXECUTE kapsamı testlerinde."""
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session

_APPEND = text("SELECT audit_append_ops(:t, :a, :r, :ref, :by)")


def _sqlstate(e: DBAPIError) -> str | None:
    return getattr(e.orig, "sqlstate", None)


async def _rows(sessions, tenant: uuid.UUID, by: str) -> list[tuple]:
    async with tenant_session(sessions, tenant) as s:
        return [tuple(r) for r in await s.execute(
            text("SELECT tenant_id, user_id, actor_type, action, resource, detail FROM audit_log "
                 "WHERE tenant_id = :t AND detail->>'by' = :by"), {"t": tenant, "by": by})]


async def test_writes_only_given_tenant_and_restores_context(owner_engine, tenants):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    sessions = async_sessionmaker(owner_engine, expire_on_commit=False)
    by, number, ref = f"operator:{uuid.uuid4()}", str(uuid.uuid4()), uuid.uuid4()
    async with tenant_session(sessions, globex) as s:                   # bağlam başka kurumda
        await s.execute(_APPEND, {"t": acme, "a": "voice.phone_assigned", "r": number, "ref": ref, "by": by})
        assert (await s.execute(text("SELECT current_setting('app.tenant_id', true)"))).scalar() == str(globex)
        assert (await s.execute(text("SELECT count(*) FROM audit_log WHERE detail->>'by' = :by"),
                                {"by": by})).scalar() == 0
    assert await _rows(sessions, acme, by) == [(acme, None, "system", "voice.phone_assigned", number,
                                                 {"by": by, "ref": str(ref)})]
    assert await _rows(sessions, globex, by) == []


async def test_without_previous_context_restores_empty(owner_engine, tenants):
    acme = tenants["acme"]["tenant"]
    async with owner_engine.begin() as c:
        await c.execute(_APPEND, {"t": acme, "a": "voice.phone_disabled", "r": str(uuid.uuid4()), "ref": None,
                                  "by": "operator:bos-baglam"})
        assert (await c.execute(text("SELECT current_setting('app.tenant_id', true)"))).scalar() in ("", None)


@pytest.mark.parametrize(("action", "resource", "by"), [
    ("tenant.billing_changed", "r", "operator:x"),       # izinli küme dışı
    ("voice.phone_deleted", "r", "operator:x"),
    (None, "r", "operator:x"),
    ("voice.phone_reassigned", "x" * 65, "operator:x"),  # kaynak en çok 64
    ("voice.phone_reassigned", None, "operator:x"),
    ("voice.phone_reassigned", "r", "   "),              # işlemi yapan boş olamaz
    ("voice.phone_reassigned", "r", "o" * 201),          # en çok 200
])
async def test_rejects_invalid_input_and_writes_nothing(owner_engine, tenants, action, resource, by):
    acme = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(owner_engine, expire_on_commit=False)
    with pytest.raises(DBAPIError) as e:
        async with tenant_session(sessions, acme) as s:
            await s.execute(_APPEND, {"t": acme, "a": action, "r": resource, "ref": None, "by": by})
    assert _sqlstate(e.value) == "22023"
    assert await _rows(sessions, acme, by) == []


async def test_unknown_tenant_is_p0002(owner_engine, tenants):
    sessions = async_sessionmaker(owner_engine, expire_on_commit=False)
    for tenant in (uuid.uuid4(), None):
        with pytest.raises(DBAPIError) as e:
            async with owner_engine.begin() as c:
                await c.execute(_APPEND, {"t": tenant, "a": "voice.phone_assigned", "r": "r", "ref": None,
                                          "by": "operator:yok"})
        assert _sqlstate(e.value) == "P0002"
    assert await _rows(sessions, tenants["acme"]["tenant"], "operator:yok") == []
