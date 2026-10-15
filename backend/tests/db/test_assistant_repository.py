"""Asistan repository'si gerçek Postgres'te: tanım jsonb, koleksiyon yeniden bağlama, kiracı süzgeci."""
import uuid

from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.portal_api.wiring.transaction import PgTenantScope
from hisar_core.config import get_settings
from hisar_core.limits import load_defaults
from modules.connections.adapters.pg_tables import PgConnectionsTables
from modules.conversations.adapters.pg_tables import PgConversationsTables
from modules.harness.adapters.pg_tables import PgHarnessTables
from modules.knowledge.adapters.pg_tables import PgKnowledgeTables
from modules.platform.adapters.pg_approvals import PgApprovals
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.adapters.pg_idempotency import PgIdempotency
from modules.studio.adapters.pg_tables import PgStudioTables
from modules.studio.contract import Definition

DEFAULTS = load_defaults(get_settings().limits_file)
DEF = Definition("strong", "Talimat — Türkçe", ("search_documents", "calculate"), 0.1, "markdown", 6)


async def test_create_rebind_update_delete(app_engine, tenants):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    scope = PgTenantScope(async_sessionmaker(app_engine), DEFAULTS, audit=PgAuditLog, approvals=PgApprovals, idempotency=PgIdempotency, harness=PgHarnessTables, knowledge=PgKnowledgeTables, connections=PgConnectionsTables, studio=PgStudioTables, conversations=PgConversationsTables)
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
        await uow.collections.delete(c2)
    async with scope(acme) as uow:
        # Modüller arası FK yok (göç 0048, HS): bağı studio'nun olay tüketicisi kaldırır (tests/contracts/knowledge)
        assert (await uow.assistants.get(aid)).collection_ids == (c2,)
        await uow.assistants.set_collections(aid, ())
    async with scope(globex) as uow:
        assert await uow.assistants.get(aid) is None                       # çapraz kiracı
        assert a.slug not in await uow.assistants.slugs()                  # `AssistantSlugs` (M4) kiracı süzgeçli
    async with scope(acme) as uow:
        assert a.slug in await uow.assistants.slugs()
        await uow.assistants.delete(aid)
        assert await uow.assistants.get(aid) is None


async def test_audit_recent_hides_detail_and_filters(app_engine, tenants):
    acme = tenants["acme"]["tenant"]
    scope = PgTenantScope(async_sessionmaker(app_engine), DEFAULTS, audit=PgAuditLog, approvals=PgApprovals, idempotency=PgIdempotency, harness=PgHarnessTables, knowledge=PgKnowledgeTables, connections=PgConnectionsTables, studio=PgStudioTables, conversations=PgConversationsTables)
    async with scope(acme) as uow:
        await uow.audit.append("auth.login", actor_type="user", detail={"email": "x@y"})
        await uow.audit.append("collection.created", actor_type="user", detail={"by": "kc-1"})
    async with scope(acme) as uow:
        rows = await uow.audit.recent(5, exclude_prefixes=("auth.",))
    assert rows[0][0] == "collection.created" and all(not a.startswith("auth.") for a, _ in rows)
