"""knowledge'ın kendi kiracı işlemi gerçek Postgres'te (M2 adım 6): genel RAG API'sinin koleksiyon açması — API
anahtarının denetim kaydı (audit_log kısıtı: user | assistant | system), api_access sütunu, kiracı ayrımı."""
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.config import get_settings
from hisar_core.limits import Limit, load_defaults
from modules.knowledge.adapters.pg_unit import PgKnowledgeScope
from modules.knowledge.contract import api_visible
from modules.knowledge.services.collections_service import CollectionsService
from modules.knowledge.services.public_api import api_principal
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.adapters.pg_idempotency import PgIdempotency
from modules.platform.contract import ApiKeyIdentity

# Ortak test kiracısında başka testler de koleksiyon açar: sınır bu testin konusu değil
DEFAULTS = {**load_defaults(get_settings().limits_file), Limit.COLLECTIONS_PER_TENANT: 10_000}


class _Store:
    async def delete_prefix(self, prefix):
        return 0


async def test_api_key_creates_api_visible_collection_with_system_audit(app_engine, tenants):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    scope = PgKnowledgeScope(async_sessionmaker(app_engine, expire_on_commit=False), DEFAULTS, None,
                             audit=PgAuditLog, idempotency=PgIdempotency)
    svc = CollectionsService(scope, _Store())
    actor = api_principal(ApiKeyIdentity("sk-x", acme, "team", "uygulama", {}))
    created = await svc.create(actor, "API derlemi", None, [], api_access=True)
    assert created.api_access and api_visible(created)
    async with scope(acme) as unit:
        row = (await unit.collections._s.execute(text(
            "SELECT actor_type, detail->>'by' AS by FROM audit_log WHERE tenant_id = :t AND resource = :r"),
            {"t": acme, "r": str(created.id)})).one()
    assert (row.actor_type, row.by) == ("system", "api:uygulama")
    async with scope(globex) as unit:
        assert await unit.collections.get(created.id) is None          # başka kiracı görmez
