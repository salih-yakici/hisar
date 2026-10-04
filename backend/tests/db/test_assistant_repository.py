"""Asistan repository'si gerçek Postgres'te: tanım jsonb, koleksiyon yeniden bağlama, kiracı süzgeci."""
import uuid

from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.assistants import Definition
from hisar_core.config import get_settings
from hisar_core.limits import load_defaults
from portal_api.repositories.uow import PgTenantScope

DEFAULTS = load_defaults(get_settings().limits_file)
DEF = Definition("strong", "Talimat — Türkçe", ("search_documents", "calculate"), 0.1, "markdown", 6)


async def test_create_rebind_update_delete(app_engine, tenants):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    scope = PgTenantScope(async_sessionmaker(app_engine), DEFAULTS)
    async with scope(acme) as uow:
        c1 = await uow.collections.create(f"a-{uuid.uuid4().hex[:6]}", None, ())
        c2 = await uow.collections.create(f"b-{uuid.uuid4().hex[:6]}", None, ("ik",))
        aid = await uow.assistants.create(f"test-{uuid.uuid4().hex[:6]}", "Test", None, "ik-politika", 1, DEF, None)
        await uow.assistants.set_collections(aid, (c1, c2))
    async with scope(acme) as uow:
        a = await uow.assistants.get(aid)
        assert a.definition == DEF and set(a.collection_ids) == {c1, c2}
        await uow.assistants.set_collections(aid, (c2,))
        await uow.assistants.update(aid, "Yeni", "açıklama", Definition("medium", "x", (), 0.2))
    async with scope(acme) as uow:
        a = await uow.assistants.get(aid)
        assert a.collection_ids == (c2,) and a.name == "Yeni" and a.definition.model == "medium"
        await uow.collections.delete(c2)                                   # bağ kendiliğinden düşer
    async with scope(acme) as uow:
        assert (await uow.assistants.get(aid)).collection_ids == ()
    async with scope(globex) as uow:
        assert await uow.assistants.get(aid) is None                       # çapraz kiracı
    async with scope(acme) as uow:
        await uow.assistants.delete(aid)
        assert await uow.assistants.get(aid) is None
