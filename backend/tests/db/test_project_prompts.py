"""Hazır prompt'lar ve uzun talimat gerçek Postgres'te (göç 0130, PPY; security §5 şart 1.6): `project_prompts`'ta başka
kurumun satırı görünmez ve yazılamaz (RLS + FORCE), `hisar_ro` okuyamaz, prompt yalnızca kendi kurumunun projesine
bağlanır; saklama sınırları; göç 4.000'den uzun talimatla geri alınıp yeniden kurulur (metin kesilmez)."""
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from modules.conversations.adapters.pg_project_prompts import PgProjectPromptRepository
from modules.conversations.adapters.pg_projects import PgProjectRepository
from tests.db.test_projects import pair, superuser_engine  # noqa: F401  (iki taze kurum, aynı fikstür)
from tests.fixtures.db import _alembic, restore_head


async def test_rls_ro_and_tenant_bound_project(app_engine, owner_engine, ro_engine, app_sessions, pair):  # noqa: F811
    (a, (ua, _)), (b, (ub, _)) = pair
    projects = {}
    for t, u in ((a, ua), (b, ub)):
        async with tenant_session(app_sessions, t) as s:
            projects[t] = (await PgProjectRepository(s, t).create(u, "Proje", "")).id
            await PgProjectPromptRepository(s, t).create(projects[t], "Ad", "Metin")
    async with app_engine.connect() as conn:                                       # bağlamsız: sıfır satır
        assert (await conn.execute(text("SELECT count(*) FROM project_prompts"))).scalar() == 0
    async with tenant_session(app_sessions, a) as s:
        seen = (await s.execute(text("SELECT tenant_id FROM project_prompts WHERE tenant_id = ANY(:i)"),
                                {"i": [a, b]})).scalars().all()
        assert seen == [a]
        changed = await s.execute(text("UPDATE project_prompts SET name = 'x' WHERE tenant_id = :b"), {"b": b})
        assert changed.rowcount == 0
        assert not await PgProjectRepository(s, a).lock(projects[b])
    insert = text("INSERT INTO project_prompts (tenant_id, project_id, name, body) VALUES (:t, :p, 'x', 'x')")
    with pytest.raises(DBAPIError, match="row-level security"):                    # başka kurum adına yazılamaz
        async with tenant_session(app_sessions, a) as s:
            await s.execute(insert, {"t": b, "p": projects[b]})
    with pytest.raises(IntegrityError):                                            # başka kurumun projesine bağlanmaz
        async with tenant_session(app_sessions, a) as s:
            await s.execute(insert, {"t": a, "p": projects[b]})
    async with owner_engine.connect() as conn:
        row = (await conn.execute(text("""
            SELECT relrowsecurity AND relforcerowsecurity,
                   (SELECT count(*) FROM pg_policy p WHERE p.polrelid = c.oid AND p.polqual IS NOT NULL
                                                       AND p.polwithcheck IS NOT NULL)
              FROM pg_class c WHERE relname = 'project_prompts'"""))).one()
    assert tuple(row) == (True, 1)
    with pytest.raises(DBAPIError, match="permission denied"):
        async with ro_engine.connect() as conn:
            await conn.execute(text("SELECT 1 FROM project_prompts"))


async def test_storage_limits_and_cascade(app_sessions, pair):  # noqa: F811
    (t, (owner, _)), _ = pair
    async with tenant_session(app_sessions, t) as s:
        project = await PgProjectRepository(s, t).create(owner, "Proje", "x" * 20_000)
        await PgProjectPromptRepository(s, t).create(project.id, "x" * 80, "x" * 100_000)
    for name, body in (("", "x"), ("x" * 81, "x"), ("Ad", ""), ("Ad", "x" * 100_001)):
        with pytest.raises(IntegrityError):
            async with tenant_session(app_sessions, t) as s:
                await PgProjectPromptRepository(s, t).create(project.id, name, body)
    async with tenant_session(app_sessions, t) as s:
        assert await PgProjectRepository(s, t).delete(owner, project.id) == []
        assert (await s.execute(text("SELECT count(*) FROM project_prompts WHERE tenant_id = :t"),
                                {"t": t})).scalar() == 0


async def test_migration_round_trips_with_long_instructions(migrated, superuser_engine, app_sessions, pair,  # noqa: F811
                                                            tenants):
    """Geri almada uzun talimat kesilmez ve okunur; `NOT VALID` CHECK o satırın her güncellemesini ve yeni uzun satırı
    reddeder, kısa satır değişir; yeniden kurulumda uzun talimat yine değiştirilebilir."""
    (t, (owner, _)), _ = pair
    long = "ş" * 12_000
    async with tenant_session(app_sessions, t) as s:
        repo = PgProjectRepository(s, t)
        kept, short = (await repo.create(owner, "Uzun", long)).id, (await repo.create(owner, "Kısa", "Kısa")).id
        await PgProjectPromptRepository(s, t).create(kept, "Ad", "Metin")
    rename = text("UPDATE projects SET name = 'Yeni' WHERE id = :i")
    try:
        _alembic(migrated, "downgrade", "0129")
        async with superuser_engine.begin() as conn:
            assert (await conn.execute(text("SELECT to_regclass('project_prompts')"))).scalar() is None
            assert (await conn.execute(text("SELECT instructions FROM projects WHERE id = :i"), {"i": kept})
                    ).scalar() == long
            await conn.execute(rename, {"i": short})
        for statement, params in ((rename, {"i": kept}),
                                  (text("INSERT INTO projects (tenant_id, user_id, name, instructions) "
                                        "VALUES (:t, :u, 'x', :x)"), {"t": t, "u": owner, "x": "x" * 4001})):
            with pytest.raises(IntegrityError, match="projects_instructions_check"):
                async with superuser_engine.begin() as conn:
                    await conn.execute(statement, params)
    finally:
        await restore_head(migrated, async_sessionmaker(superuser_engine), tenants)
    async with tenant_session(app_sessions, t) as s:
        updated = await PgProjectRepository(s, t).update(kept, owner, "Yeni", long, version=1, by_other=False)
        assert updated.instructions == long
        assert await PgProjectPromptRepository(s, t).list(kept) == []
        assert await PgProjectPromptRepository(s, t).get(kept, uuid.uuid4()) is None
