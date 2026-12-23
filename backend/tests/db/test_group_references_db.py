"""YT3 K6: grup silmede kayıtlardaki yollar (gerçek Postgres, RLS'li uygulama rolü). Sayım ve temizlik yolu ve alt
yollarını kapsar, önek olan başka yola dokunmaz; tek kullanır grubu sayılır; koleksiyonun parça kopyası
(`chunks.acl_groups`) aynı işlemde yenilenir; başka kiracının kaydı görünmez."""
import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from modules.conversations.adapters.pg_group_refs import PgProjectGroupRefs
from modules.knowledge.adapters.pg_group_refs import PgCollectionGroupRefs
from modules.studio.adapters.pg_group_refs import PgAssistantGroupRefs


async def _tenant(owner_engine) -> dict:
    ids = {k: uuid.uuid4() for k in ("tenant", "a1", "a2", "c1", "c2", "doc")}
    slug = f"grp-{uuid.uuid4().hex[:6]}"
    async with tenant_session(async_sessionmaker(owner_engine), ids["tenant"]) as c:   # bağlam önce: RLS
        await c.execute(text("INSERT INTO tenants (id, name, slug) VALUES (:id, :s, :s)"),
                        {"id": ids["tenant"], "s": slug})
        for key, allowed, edit in (("a1", ["departman/finans/muhasebe", "departmanlar"], ["departman"]),
                                   ("a2", ["departman/finans"], [])):
            await c.execute(text("""INSERT INTO assistants (id, tenant_id, slug, name, definition, allowed_groups,
                                                           edit_groups)
                                    VALUES (:id, :t, :slug, 'A', '{}'::jsonb, :g, :e)"""),
                            {"id": ids[key], "t": ids["tenant"], "slug": f"asistan-{key}", "g": allowed, "e": edit})
        for key, allowed in (("c1", ["departman/finans", "satis"]), ("c2", ["satis"])):
            await c.execute(text("INSERT INTO collections (id, tenant_id, name, allowed_groups) VALUES (:id, :t, :n, :g)"),
                            {"id": ids[key], "t": ids["tenant"], "n": key, "g": allowed})
        await c.execute(text("INSERT INTO documents (id, tenant_id, collection_id, filename, mime_type, object_key) "
                             "VALUES (:id, :t, :c, 'a.pdf', 'application/pdf', :k)"),
                        {"id": ids["doc"], "t": ids["tenant"], "c": ids["c1"], "k": f"{slug}/a.pdf"})
        await c.execute(text("INSERT INTO chunks (tenant_id, collection_id, document_id, document_version, ordinal, "
                             "content, acl_groups, embedding) VALUES (:t, :c, :d, 1, 0, 'x', :g, "
                             "array_fill(0.1::real, ARRAY[1024])::vector)"),
                        {"t": ids["tenant"], "c": ids["c1"], "d": ids["doc"], "g": ["departman/finans", "satis"]})
    return ids


async def test_count_sole_use_and_remove_by_path_prefix(app_engine, owner_engine):
    ids, other = await _tenant(owner_engine), await _tenant(owner_engine)
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    async with tenant_session(sessions, ids["tenant"]) as s:
        assistants, collections = PgAssistantGroupRefs(s, ids["tenant"]), PgCollectionGroupRefs(s, ids["tenant"])
        assert await assistants.count("departman") == 2                 # a1 düzenler + kullanır, a2 kullanır
        assert await assistants.count("departman/finans") == 2
        assert await assistants.count("departman/fin") == 0              # önek değil yol segmenti
        assert await assistants.sole_use("departman/finans") == 1        # a2'nin tek kullanır grubu
        assert await collections.count("departman/finans") == 1 and await collections.sole_use("departman") == 0
        assert await assistants.remove("departman/finans") == 2
        assert await collections.remove("departman/finans") == 1
    async with tenant_session(sessions, ids["tenant"]) as s:
        rows = {r.id: (r.allowed_groups, r.edit_groups) for r in (await s.execute(
            text("SELECT id, allowed_groups, edit_groups FROM assistants WHERE tenant_id = :t"),
            {"t": ids["tenant"]})).all()}
        assert rows[ids["a1"]] == (["departmanlar"], ["departman"])
        assert rows[ids["a2"]] == ([], [])
        groups = (await s.execute(text("SELECT allowed_groups FROM collections WHERE id = :c"),
                                  {"c": ids["c1"]})).scalar_one()
        acl = (await s.execute(text("SELECT acl_groups FROM chunks WHERE collection_id = :c"),
                               {"c": ids["c1"]})).scalar_one()
        assert groups == acl == ["satis"]
    async with tenant_session(sessions, other["tenant"]) as s:          # başka kiracı etkilenmedi
        assert await PgAssistantGroupRefs(s, other["tenant"]).count("departman/finans") == 2


async def test_granted_lists_records_whose_levels_name_the_groups(app_engine, owner_engine):
    """YT3 adım 8 (Erişim sekmesi › Kaynaklar): kademelerinden birinde etkin gruplardan biri geçen kayıtlar."""
    ids = await _tenant(owner_engine)
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    async with tenant_session(sessions, ids["tenant"]) as s:
        found = await PgAssistantGroupRefs(s, ids["tenant"]).granted(("departman",))
        assert [(r.kind, r.id, r.grants.edit) for r in found] == [("assistant", str(ids["a1"]), ("departman",))]
        cols = await PgCollectionGroupRefs(s, ids["tenant"]).granted(("satis",))
        assert sorted(r.name for r in cols) == ["c1", "c2"] and cols[0].grants.allowed
        assert await PgCollectionGroupRefs(s, ids["tenant"]).granted(()) == []


async def test_project_shares_follow_group_deletion(app_engine, owner_engine):
    """PPY (security şart 2.13): kişisel projenin grup paylaşımı ağaçla gider, önek olan başka yol kalır, sürüm projede bir kez
    artar; başka kiracının satırı etkilenmez."""
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    made = []
    for ids in (await _tenant(owner_engine), await _tenant(owner_engine)):
        t, project = ids["tenant"], uuid.uuid4()
        async with tenant_session(sessions, t) as s:
            user = (await s.execute(text("INSERT INTO users (tenant_id, idp_subject, email) VALUES (:t, :s, :s) "
                                         "RETURNING id"), {"t": t, "s": f"kc-{project.hex[:8]}"})).scalar_one()
            await s.execute(text("INSERT INTO projects (tenant_id, id, user_id, name) VALUES (:t, :p, :u, 'Gizli ad')"),
                            {"t": t, "p": project, "u": user})
            for path in ("departman/finans", "departman/finans/muhasebe", "departmanlar"):
                await s.execute(text("INSERT INTO project_shares (tenant_id, project_id, group_path, level) "
                                     "VALUES (:t, :p, :g, 'edit')"), {"t": t, "p": project, "g": path})
        made.append((t, project))
    (t, project), (other, untouched) = made
    async with tenant_session(sessions, t) as s:
        refs = PgProjectGroupRefs(s, t)
        assert (await refs.count("departman"), await refs.count("departman/fin")) == (1, 0)
        assert await refs.sole_use("departman") == 0 and await refs.granted(("departmanlar",)) == []
        assert await refs.remove("departman/finans") == 1
    left = text("SELECT p.version, array_agg(s.group_path ORDER BY s.group_path) FROM projects p JOIN project_shares s "
                "ON (s.tenant_id, s.project_id) = (p.tenant_id, p.id) WHERE p.id = :p GROUP BY p.version")
    async with tenant_session(sessions, t) as s:
        assert tuple((await s.execute(left, {"p": project})).one()) == (2, ["departmanlar"])
    async with tenant_session(sessions, other) as s:
        version, paths = (await s.execute(left, {"p": untouched})).one()
        assert (version, len(paths)) == (1, 3)
