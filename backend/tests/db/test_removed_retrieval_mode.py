"""Kalkan `routed` arama kipi gerçek Postgres'te (AHD, ANAYASA §15.41): güncellemeden önce saklanmış taslak ve değişmez
yayın sürümü göçsüz `auto` okunur; sürüm satırı değişmez, taslak yeniden yazılınca `auto` saklanır."""
from typing import cast
from uuid import uuid4

from sqlalchemy import text

from hisar_core.db import tenant_session
from modules.studio.adapters.pg_assistant_catalog import PgAssistantCatalog
from modules.studio.adapters.pg_assistants import PgAssistantRepository
from modules.studio.contract import Definition, RetrievalMode

# `to_dict` değeri olduğu gibi yazar: güncelleme öncesi satırın aynısı
OLD = Definition("strong", "Ara.", ("search_documents",), retrieval_mode=cast(RetrievalMode, "routed"))
STORED_DRAFT = text("SELECT definition->>'retrieval_mode' FROM assistants WHERE tenant_id = :t AND id = :a")
STORED_VERSION = text("SELECT definition->>'retrieval_mode' FROM assistant_versions "
                      "WHERE tenant_id = :t AND assistant_id = :a")


async def test_stored_draft_and_published_version_read_as_auto(app_sessions, tenants):
    t, slug = tenants["acme"]["tenant"], f"routed-{uuid4().hex[:6]}"
    async with tenant_session(app_sessions, t) as s:
        repo = PgAssistantRepository(s, t)
        aid = await repo.create(slug, "Eski kip", None, None, None, OLD, None)
        await repo.add_version(aid, OLD, (), {}, "a" * 64, "v1", "test")
        assert (await s.execute(STORED_DRAFT, {"t": t, "a": aid})).scalar_one() == "routed"
    try:
        catalog = PgAssistantCatalog(app_sessions)
        for version in ("draft", None, 1):                                   # taslak, yayındaki, sabit sürüm
            assert (await catalog.get(t, slug, version)).definition.retrieval_mode is RetrievalMode.AUTO, version
        async with tenant_session(app_sessions, t) as s:
            repo = PgAssistantRepository(s, t)
            draft, published = await repo.get(aid), await repo.version(aid, 1)
            assert draft.definition.retrieval_mode is published.definition.retrieval_mode is RetrievalMode.AUTO
            await repo.update(aid, draft.name, None, draft.definition)
            assert (await s.execute(STORED_DRAFT, {"t": t, "a": aid})).scalar_one() == "auto"
            assert (await s.execute(STORED_VERSION, {"t": t, "a": aid})).scalar_one() == "routed"
    finally:
        async with tenant_session(app_sessions, t) as s:
            await PgAssistantRepository(s, t).delete(aid)
