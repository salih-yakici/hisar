"""studio `studio_assistant_exists` (göç 0118, TEL adım 2b): var / yok / başka kurumun asistanı `false`, arşivli asistan
`true` (bilerek: "var mı"), önceki kurum bağlamı geri yüklenir, satır kilidi işlem sonuna kadar silmeyi bekletir. Sahip
rol (`hisar_owner`) çağırır: çalışma zamanı rollerinin çağıramaması adım 4'ün EXECUTE kapsamı testlerinde."""
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session

_EXISTS = text("SELECT studio_assistant_exists(:t, :a)")


async def _new_assistant(sessions, tenant: uuid.UUID, *, archived: bool = False) -> uuid.UUID:
    aid = uuid.uuid4()
    async with tenant_session(sessions, tenant) as s:
        await s.execute(text("INSERT INTO assistants (id, tenant_id, slug, name, definition, archived_at, archived_by) "
                             "VALUES (:id, :t, :slug, 'Telefon', '{}'::jsonb, "
                             "CASE WHEN :arch THEN now() END, CASE WHEN :arch THEN 'u' END)"),
                        {"id": aid, "t": tenant, "slug": f"tel-{aid.hex[:8]}", "arch": archived})
    return aid


async def test_existing_missing_and_other_tenant(owner_engine, tenants):
    acme, globex = tenants["acme"], tenants["globex"]
    async with owner_engine.begin() as c:
        async def exists(t, a) -> bool:
            return (await c.execute(_EXISTS, {"t": t, "a": a})).scalar_one()
        assert await exists(acme["tenant"], acme["assistant"]) is True
        assert await exists(acme["tenant"], uuid.uuid4()) is False
        assert await exists(acme["tenant"], globex["assistant"]) is False      # başka kurumun asistanı
        assert await exists(uuid.uuid4(), acme["assistant"]) is False          # bilinmeyen kurum
        assert await exists(None, acme["assistant"]) is False


async def test_archived_assistant_counts_as_existing(owner_engine, tenants):
    acme = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(owner_engine, expire_on_commit=False)
    archived = await _new_assistant(sessions, acme, archived=True)
    async with owner_engine.begin() as c:
        assert (await c.execute(_EXISTS, {"t": acme, "a": archived})).scalar_one() is True


@pytest.mark.parametrize("previous", ["globex", None])
async def test_restores_previous_context(owner_engine, tenants, previous):
    acme = tenants["acme"]
    sessions = async_sessionmaker(owner_engine, expire_on_commit=False)
    if previous is None:
        async with owner_engine.begin() as c:
            assert (await c.execute(_EXISTS, {"t": acme["tenant"], "a": acme["assistant"]})).scalar_one() is True
            assert (await c.execute(text("SELECT current_setting('app.tenant_id', true)"))).scalar() in ("", None)
        return
    other = tenants[previous]["tenant"]
    async with tenant_session(sessions, other) as s:
        assert (await s.execute(_EXISTS, {"t": acme["tenant"], "a": acme["assistant"]})).scalar_one() is True
        assert (await s.execute(text("SELECT current_setting('app.tenant_id', true)"))).scalar() == str(other)


async def test_lock_blocks_delete_until_transaction_ends(owner_engine, tenants):
    acme = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(owner_engine, expire_on_commit=False)
    aid = await _new_assistant(sessions, acme)
    delete = text("DELETE FROM assistants WHERE tenant_id = :t AND id = :a")
    async with owner_engine.connect() as holder:
        tx = await holder.begin()
        assert (await holder.execute(_EXISTS, {"t": acme, "a": aid})).scalar_one() is True
        with pytest.raises(DBAPIError) as e:                                   # kilit tutuluyor: silme bekler
            async with tenant_session(sessions, acme) as s:
                await s.execute(text("SET LOCAL lock_timeout = '300ms'"))
                await s.execute(delete, {"t": acme, "a": aid})
        assert getattr(e.value.orig, "sqlstate", None) == "55P03"
        await tx.commit()
    async with tenant_session(sessions, acme) as s:                            # işlem bitti: silinir
        assert (await s.execute(delete, {"t": acme, "a": aid})).rowcount == 1
