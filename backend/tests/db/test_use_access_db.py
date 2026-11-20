"""YT3 K6, K9 (gerçek Postgres, RLS'li uygulama rolü): kurulu ajan, bağlantı ve sesin kullanır grupları. Grup silmede
sayım / tek erişim / temizlik yol ve alt yollarını kapsar (sahip modülün adaptörü); harness kataloğu bağlantının
gruplarını taşır; gruplu kurulu ajan Agent Protocol kataloğunda yok ama çözümlemede var; erişim değişikliği
denetim kaydıyla aynı işlemde; başka kiracının kaydı görünmez."""
import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from modules.connections.adapters.pg_group_refs import PgConnectionGroupRefs
from modules.connections.adapters.pg_mcp import PgMcpRepository
from modules.connections.adapters.pg_tool_catalog import PgToolCatalog
from modules.marketplace.adapters.pg_marketplace import PgMarketplaceStore
from modules.marketplace.adapters.pg_tables import PgMarketplaceTables
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.voice.adapters.pg_library import PgVoiceStore
from modules.voice.adapters.pg_tables import PgVoiceTables
from tests.db.test_marketplace_schema import _package


async def _tenant(owner_engine, ops_engine) -> dict:
    ids = {"tenant": uuid.uuid4(), "v1": uuid.uuid4(), "v2": uuid.uuid4()}
    slug = f"use-{uuid.uuid4().hex[:6]}"
    pkg, version = await _package(ops_engine, uuid.uuid4().hex * 2)
    async with tenant_session(async_sessionmaker(owner_engine), ids["tenant"]) as c:
        await c.execute(text("INSERT INTO tenants (id, name, slug) VALUES (:id, :s, :s)"),
                        {"id": ids["tenant"], "s": slug})
        for name, groups in (("jira", ["departman/finans"]), ("crm", ["satis", "departman/finans/muhasebe"]),
                             ("acik", [])):
            await c.execute(text("""INSERT INTO mcp_connections (tenant_id, slug, name, url, hosting, server_name,
                                                                 status, allowed_groups)
                                    VALUES (:t, :s, :s, 'https://x.example.com', 'cloud', :sn, 'approved', :g)"""),
                            {"t": ids["tenant"], "s": name, "sn": f"h{slug}_{name}".replace("-", "_"), "g": groups})
        for key, groups in (("v1", ["departman/finans"]), ("v2", [])):
            await c.execute(text("""INSERT INTO voice_profiles (tenant_id, id, name, owner_name, requested_by,
                                                                allowed_groups)
                                    VALUES (:t, :i, :n, 'Ayşe', 'u-1', :g)"""),
                            {"t": ids["tenant"], "i": ids[key], "n": f"Ses {key}", "g": groups})
        for name, groups in (("destek", ["departman"]), ("herkes", [])):
            await c.execute(text("""INSERT INTO installations (tenant_id, slug, package_id, version, installed_by,
                                                               allowed_groups)
                                    VALUES (:t, :s, :p, :v, 'u-1', :g)"""),
                            {"t": ids["tenant"], "s": name, "p": pkg, "v": version, "g": groups})
    return ids


async def test_group_refs_count_sole_use_and_remove_for_use_only_resources(app_engine, owner_engine, ops_engine):
    ids, other = await _tenant(owner_engine, ops_engine), await _tenant(owner_engine, ops_engine)
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    async with tenant_session(sessions, ids["tenant"]) as s:
        connections = PgConnectionGroupRefs(s, ids["tenant"])
        voices, market = PgVoiceTables(s, ids["tenant"]), PgMarketplaceTables(s, ids["tenant"])
        assert (connections.kind, voices.group_refs.kind, market.group_refs.kind) == \
            ("connection", "voice", "installation")
        assert await connections.count("departman/finans") == 2           # jira + crm (alt yol)
        assert await connections.count("departman/fin") == 0               # segment, önek değil
        assert await connections.sole_use("departman/finans") == 1         # jira'nın tek grubu
        assert await voices.group_refs.sole_use("departman") == 1
        assert await market.group_refs.count("departman") == 1
        assert await voices.access.groups() == {str(ids["v1"]): ("departman/finans",)}
        assert await connections.remove("departman/finans") == 2
        assert await voices.group_refs.remove("departman") == 1
        assert await market.group_refs.remove("departman") == 1
    async with tenant_session(sessions, ids["tenant"]) as s:
        rows = dict((await s.execute(text("SELECT slug, allowed_groups FROM mcp_connections WHERE tenant_id = :t"),
                                     {"t": ids["tenant"]})).all())
        assert rows == {"jira": [], "crm": ["satis"], "acik": []}
        assert await PgVoiceTables(s, ids["tenant"]).access.groups() == {}
    async with tenant_session(sessions, other["tenant"]) as s:            # başka kiracı etkilenmedi
        assert await PgConnectionGroupRefs(s, other["tenant"]).count("departman/finans") == 2


async def test_catalog_carries_connection_groups_and_access_writes_audit(app_engine, owner_engine, ops_engine):
    ids = await _tenant(owner_engine, ops_engine)
    tenant = ids["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    servers = {s.slug: s for s in await PgToolCatalog(sessions, PgAuditLog).approved(tenant, ("jira", "acik"))}
    assert servers["jira"].allowed_groups == ("departman/finans",) and servers["acik"].allowed_groups == ()
    async with tenant_session(sessions, tenant) as s:
        repo = PgMcpRepository(s, tenant)
        jira = next(c for c in await repo.list() if c.slug == "jira")
        await repo.set_allowed_groups(jira.id, ("satis",))
        assert (await repo.get(jira.id)).allowed_groups == ("satis",)

    store = PgMarketplaceStore(sessions, audit=PgAuditLog)
    assert [a.slug for a in await store.agents(tenant, name=None, sort="name", descending=False, limit=10,
                                               offset=0)] == ["herkes"]          # gruplu ajan katalogda yok
    assert await store.count_agents(tenant, None) == 1
    assert (await store.agent(tenant, "destek")).allowed_groups == ("departman",)   # çözümleme görür
    got = await store.set_access(tenant, "herkes", ("satis",), "u-admin")
    assert got.allowed_groups == ("satis",)
    await store.set_access(tenant, "herkes", ("satis",), "u-admin")                 # değişmedi: kayıt yok

    voice = await PgVoiceStore(sessions, PgAuditLog).set_access(tenant, ids["v2"], ("satis",), "u-admin")
    assert voice.allowed_groups == ("satis",)
    async with tenant_session(sessions, tenant) as s:
        audit = (await s.execute(text("SELECT action, detail FROM audit_log WHERE tenant_id = :t "
                                      "AND action IN ('installation.access', 'voice.access') ORDER BY created_at"),
                                 {"t": tenant})).all()
    assert [a.action for a in audit] == ["installation.access", "voice.access"]
    assert audit[0].detail["groups"] == ["satis"] and audit[0].detail["old_groups"] == []


async def test_granted_lists_use_only_records_of_the_groups(app_engine, owner_engine, ops_engine):
    """YT3 adım 8 (Erişim sekmesi › Kaynaklar): kullanır grubunda etkin gruplardan biri geçen kayıtlar."""
    ids = await _tenant(owner_engine, ops_engine)
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    groups = ("departman", "departman/finans")
    async with tenant_session(sessions, ids["tenant"]) as s:
        assert [r.name for r in await PgConnectionGroupRefs(s, ids["tenant"]).granted(groups)] == ["jira"]
        voices = await PgVoiceTables(s, ids["tenant"]).group_refs.granted(groups)
        assert [(r.kind, r.id, r.name) for r in voices] == [("voice", str(ids["v1"]), "Ses v1")]
        market = await PgMarketplaceTables(s, ids["tenant"]).group_refs.granted(groups)
        assert [(r.kind, r.id, r.grants.allowed) for r in market] == [("installation", "destek", ("departman",))]
