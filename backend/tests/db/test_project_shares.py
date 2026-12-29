"""Proje paylaşımları gerçek Postgres'te (göç 0131, PPY; security §5 şart 2.2, 2.3, 2.13): başka kurumun satırı görünmez
ve yazılamaz (RLS + FORCE), `hisar_ro` okuyamaz, paylaşım yalnızca kendi kurumunun projesine bağlanır; özne tam olarak
biri, bütün kurum yalnızca görüntüler, özne başına tek satır; proje ya da kişi silinince satır gider; göç verisiyle geri
alınıp yeniden kurulur."""
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from modules.conversations.adapters.pg_project_shares import PgProjectShareRepository
from modules.conversations.adapters.pg_projects import PgProjectRepository
from modules.conversations.contract import ProjectShare, ShareLevel
from tests.db.test_projects import _conversation, pair, superuser_engine  # noqa: F401  (iki taze kurum, aynı fikstür)
from tests.fixtures.db import _alembic, restore_head

VIEW = ShareLevel.VIEW
INSERT = text("INSERT INTO project_shares (tenant_id, project_id, user_id, group_path, everyone, level) "
              "VALUES (:t, :p, :u, :g, :e, :l)")


def _row(tenant, project, *, user=None, group=None, everyone=False, level="view") -> dict:
    return {"t": tenant, "p": project, "u": user, "g": group, "e": everyone, "l": level}


async def _project(app_sessions, tenant, owner) -> uuid.UUID:
    async with tenant_session(app_sessions, tenant) as s:
        return (await PgProjectRepository(s, tenant).create(owner, "Proje", "Talimat")).id


async def test_rls_ro_and_tenant_bound_project(app_engine, owner_engine, ro_engine, app_sessions, pair):  # noqa: F811
    (a, (ua, _)), (b, (ub, _)) = pair
    projects = {t: await _project(app_sessions, t, u) for t, u in ((a, ua), (b, ub))}
    for t, project in projects.items():
        async with tenant_session(app_sessions, t) as s:
            await PgProjectShareRepository(s, t).add(project, ProjectShare(VIEW))
    async with app_engine.connect() as conn:                                       # bağlamsız: sıfır satır
        assert (await conn.execute(text("SELECT count(*) FROM project_shares"))).scalar() == 0
    async with tenant_session(app_sessions, a) as s:
        seen = (await s.execute(text("SELECT tenant_id FROM project_shares WHERE tenant_id = ANY(:i)"),
                                {"i": [a, b]})).scalars().all()
        assert seen == [a]
        assert await PgProjectShareRepository(s, a).for_projects([projects[b]]) == {}
        for statement in ("UPDATE project_shares SET level = 'view' WHERE tenant_id = :b",
                          "DELETE FROM project_shares WHERE tenant_id = :b"):
            assert (await s.execute(text(statement), {"b": b})).rowcount == 0
    with pytest.raises(DBAPIError, match="row-level security"):                    # başka kurum adına yazılamaz
        async with tenant_session(app_sessions, a) as s:
            await s.execute(INSERT, _row(b, projects[b], group="ik"))
    with pytest.raises(IntegrityError):                                            # başka kurumun projesine bağlanmaz
        async with tenant_session(app_sessions, a) as s:
            await s.execute(INSERT, _row(a, projects[b], group="ik"))
    async with owner_engine.connect() as conn:
        row = (await conn.execute(text("""
            SELECT relrowsecurity AND relforcerowsecurity,
                   (SELECT count(*) FROM pg_policy p WHERE p.polrelid = c.oid AND p.polqual IS NOT NULL
                                                       AND p.polwithcheck IS NOT NULL)
              FROM pg_class c WHERE relname = 'project_shares'"""))).one()
    assert tuple(row) == (True, 1)
    with pytest.raises(DBAPIError, match="permission denied"):
        async with ro_engine.connect() as conn:
            await conn.execute(text("SELECT 1 FROM project_shares"))


async def test_one_subject_one_row_and_everyone_only_views(app_sessions, pair):  # noqa: F811
    (t, (owner, other)), _ = pair
    project = await _project(app_sessions, t, owner)
    async with tenant_session(app_sessions, t) as s:
        for row in (_row(t, project, user=other, level="edit"), _row(t, project, group="ik"),
                    _row(t, project, everyone=True)):
            await s.execute(INSERT, row)
    for bad in (_row(t, project), _row(t, project, user=owner, group="x"), _row(t, project, group="x", everyone=True),
                _row(t, project, everyone=True, level="edit"), _row(t, project, group="x", level="owner"),
                _row(t, project, group=""), _row(t, project, group="x" * 201),
                _row(t, project, user=other), _row(t, project, group="ik"), _row(t, project, everyone=True)):
        with pytest.raises(IntegrityError):
            async with tenant_session(app_sessions, t) as s:
                await s.execute(INSERT, bad)


async def test_repository_and_cascades(app_sessions, superuser_engine, pair):  # noqa: F811
    (t, (owner, other)), _ = pair
    project, second = await _project(app_sessions, t, owner), await _project(app_sessions, t, owner)
    person, group, org = ProjectShare(ShareLevel.EDIT, other), ProjectShare(VIEW, group_path="ik"), ProjectShare(VIEW)
    async with tenant_session(app_sessions, t) as s:
        repo = PgProjectShareRepository(s, t)
        for share in (person, group, org):
            await repo.add(project, share)
        await repo.add(second, person)
        assert await repo.for_projects([]) == {}
        found = await repo.for_projects([project, second])
        assert (set(found[project]), found[second]) == ({person, group, org}, [person])
        await repo.remove(project, org)                                            # yalnızca o özne
        assert set((await repo.for_projects([project]))[project]) == {person, group}
        await repo.remove(project, group)
        await repo.add(project, org)
        await repo.remove(project, ProjectShare(VIEW, other))                       # yetkisinden bağımsız
        assert (await repo.for_projects([project]))[project] == [org]
    async with superuser_engine.begin() as conn:                                   # kişi silinince satırı gider
        await conn.execute(text("DELETE FROM users WHERE id = :u"), {"u": other})
    async with tenant_session(app_sessions, t) as s:
        assert await PgProjectShareRepository(s, t).for_projects([project, second]) == {project: [org]}
        assert await PgProjectRepository(s, t).delete(owner, project) == []
        assert (await s.execute(text("SELECT count(*) FROM project_shares WHERE tenant_id = :t"),
                                {"t": t})).scalar() == 0


async def test_migration_round_trips_with_data(migrated, superuser_engine, app_sessions, pair, tenants):  # noqa: F811
    """Geri almada paylaşım düşer; başkasının projesindeki sohbet kalır, bağı boşalır; sahibinki bağlı kalır ve eski
    anahtar (kurum, kişi, proje) döner. Yeniden kurulumda sürüm 1'den, işaret hayırdan başlar."""
    (t, (owner, other)), _ = pair
    project = await _project(app_sessions, t, owner)
    async with tenant_session(app_sessions, t) as s:
        await PgProjectShareRepository(s, t).add(project, ProjectShare(VIEW, other))
        await PgProjectRepository(s, t).update(project, other, "Ad", "Başkasının metni", version=1, by_other=True)
        mine, theirs = await _conversation(s, t, owner, project), await _conversation(s, t, other, project)
    links = text("SELECT id, project_id FROM conversations WHERE id = ANY(:i)")
    try:
        _alembic(migrated, "downgrade", "0130")
        async with superuser_engine.connect() as conn:
            assert (await conn.execute(text("SELECT to_regclass('project_shares')"))).scalar() is None
            rows = (await conn.execute(links, {"i": [mine, theirs]})).all()
            assert {r.id: r.project_id for r in rows} == {mine: project, theirs: None}
            forced = await conn.execute(text("SELECT relname FROM pg_class WHERE relname IN ('projects', "
                                             "'conversations') AND relrowsecurity AND relforcerowsecurity"))
            assert set(forced.scalars()) == {"projects", "conversations"}
        with pytest.raises(IntegrityError, match="conversations_project"):
            async with superuser_engine.begin() as conn:
                await conn.execute(text("UPDATE conversations SET project_id = :p WHERE id = :c"),
                                   {"p": project, "c": theirs})
    finally:
        await restore_head(migrated, async_sessionmaker(superuser_engine), tenants)
    async with tenant_session(app_sessions, t) as s:
        again = await PgProjectRepository(s, t).find(project, owner)
        assert (again.instructions, again.version, again.instructions_by_other) == ("Başkasının metni", 1, False)
        assert await PgProjectShareRepository(s, t).for_projects([project]) == {}
