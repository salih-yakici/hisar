"""Kurum sunum şablonları gerçek Postgres'te (göç 0121, SM adım 5; security koşul 3, 4, 12): başka kurumun satırı
görünmez, yazılamaz, taşınamaz (RLS + FORCE, `test_rls`'in kuralları burada: paylaşılan `TENANT_TABLES` tohumuna
yaslanılmaz); hisar_ro göremez; nesne anahtarı kurumun öneki ve satırın kimliğine bağlı; doğrulanmış nesnenin anahtarı,
özeti ve envanteri sonradan değişmez; kurum başına tek varsayılan; depo (`PgTemplateRepository`) başka kurumun
kimliğini bulamaz; göç geri alınıp yeniden kurulur."""
import uuid
from dataclasses import replace

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError

from hisar_core.db import make_engine, tenant_session
from modules.docgen.adapters.pg_templates import PgTemplateRepository
from modules.docgen.ports import NewTemplate, object_key
from tests.fixtures.db import _alembic, _url, seed_general_link, seed_presentation_template

INVENTORY = {"roles": {"cover": 0, "title_body": 1}, "fonts": ["Calibri"]}
SHA = "a" * 64


@pytest.fixture
async def superuser_engine(migrated):
    """RLS'i atlayan rol: yalnızca test kurumu açmak ve temizlemek için (uygulama asla bununla bağlanmaz)."""
    engine = make_engine(_url(migrated, "hisar"))
    yield engine
    await engine.dispose()


@pytest.fixture
async def pair(superuser_engine):
    """Bu dosyaya ait iki taze kurum; sonda kaskatla silinir (şablon satırları da)."""
    ids = [uuid.uuid4(), uuid.uuid4()]
    async with superuser_engine.begin() as conn:
        for i in ids:
            await conn.execute(text("INSERT INTO tenants (id, name, slug, status) VALUES (:i, :s, :s, 'active')"),
                               {"i": i, "s": f"sm-{i.hex[:10]}"})
    yield ids
    async with superuser_engine.begin() as conn:
        await conn.execute(text("DELETE FROM tenants WHERE id = ANY(:i)"), {"i": ids})


def _new(tenant: uuid.UUID, name: str = "Kurumsal", *, is_default: bool = False) -> NewTemplate:
    tid = uuid.uuid4()
    return NewTemplate(id=tid, name=name, object_key=object_key(tenant, tid), inventory=INVENTORY, size=1024,
                       sha256=SHA, created_by=None, is_default=is_default)


async def _seed(sessions, tenant: uuid.UUID) -> uuid.UUID:
    async with tenant_session(sessions, tenant) as s:
        return (await PgTemplateRepository(s, tenant).create(_new(tenant, is_default=True))).id


async def test_rls_hides_and_rejects_other_tenants_rows(app_engine, app_sessions, pair):
    a, b = pair
    await _seed(app_sessions, a)
    await _seed(app_sessions, b)
    async with app_engine.connect() as conn:                                       # bağlamsız: sıfır satır
        assert (await conn.execute(text("SELECT count(*) FROM presentation_templates"))).scalar() == 0
    async with tenant_session(app_sessions, a) as s:                               # yalnızca kendi satırı
        seen = set((await s.execute(text("SELECT DISTINCT tenant_id FROM presentation_templates "
                                         "WHERE tenant_id = ANY(:i)"), {"i": pair})).scalars())
        changed = await s.execute(text("UPDATE presentation_templates SET name = 'x' WHERE tenant_id = :b"),
                                  {"b": b})
        assert changed.rowcount == 0                                               # başkasının satırı değişmez
    assert seen == {a}
    with pytest.raises(DBAPIError, match="row-level security"):                    # başkası adına yazılamaz
        async with tenant_session(app_sessions, a) as s:
            await PgTemplateRepository(s, b).create(_new(b))


async def test_forced_hidden_from_read_only_role_and_verified_columns_immutable(owner_engine, ro_engine,
                                                                                app_sessions, pair):
    a, _ = pair
    template = await _seed(app_sessions, a)
    async with owner_engine.connect() as conn:
        forced = (await conn.execute(text("SELECT relrowsecurity AND relforcerowsecurity FROM pg_class "
                                          "WHERE relname = 'presentation_templates'"))).scalar_one()
    assert forced is True
    with pytest.raises(DBAPIError, match="permission denied"):
        async with ro_engine.connect() as conn:
            await conn.execute(text("SELECT 1 FROM presentation_templates"))
    for column, value in (("object_key", object_key(a, uuid.uuid4())), ("sha256", "b" * 64), ("size", 1),
                          ("inventory", "{}"), ("tenant_id", str(a))):
        with pytest.raises(DBAPIError, match="permission denied"):             # doğrulanan nesne değişmez
            async with tenant_session(app_sessions, a) as s:
                await s.execute(text(f"UPDATE presentation_templates SET {column} = :v WHERE id = :id"),
                                {"v": value, "id": template})


async def test_object_key_is_bound_to_tenant_prefix_and_row_id(app_sessions, pair):
    """Security koşul 4: anahtar sunucuda `docgen/<kurum>/<kimlik>`; başka kurumun öneki ya da başka kimlik yazılamaz,
    logo da kurumun öneki altında."""
    a, b = pair
    good = _new(a)
    for key in (object_key(b, good.id), object_key(a, uuid.uuid4()), f"docgen/{a}/../{b}/{good.id}", "x"):
        with pytest.raises(IntegrityError, match="presentation_templates_object_key"):
            async with tenant_session(app_sessions, a) as s:
                await PgTemplateRepository(s, a).create(replace(good, object_key=key))
    async with tenant_session(app_sessions, a) as s:
        await PgTemplateRepository(s, a).create(good)
    for key in (object_key(b, uuid.uuid4()), good.object_key, f"docgen/{a}/logo.png"):
        with pytest.raises(IntegrityError, match="presentation_templates_logo_key"):
            async with tenant_session(app_sessions, a) as s:
                await PgTemplateRepository(s, a).set_logo(good.id, key)


async def test_one_default_per_tenant_and_repository(app_sessions, pair):
    a, b = pair
    async with tenant_session(app_sessions, a) as s:
        repo = PgTemplateRepository(s, a)
        first = await repo.create(_new(a, "Zeytin", is_default=True))
        with pytest.raises(IntegrityError, match="presentation_templates_default"):     # UNIQUE … WHERE is_default
            async with s.begin_nested():
                extra = _new(a)
                await s.execute(text("INSERT INTO presentation_templates (tenant_id, id, name, is_default, "
                                     "object_key, inventory, size, sha256) VALUES (:t, :i, 'İkinci', true, :k, "
                                     "'{}', 1, :h)"), {"t": a, "i": extra.id, "k": extra.object_key, "h": SHA})
        second = await repo.create(_new(a, "akdeniz", is_default=True))           # varsayılan yeniye taşınır
        assert (await repo.get_default()).id == second.id and not (await repo.get(first.id)).is_default
        assert [t.name for t in await repo.list()] == ["akdeniz", "Zeytin"]           # varsayılan önce, sonra ad
        assert await repo.set_default(first.id) and (await repo.get_default()).id == first.id
        assert await repo.set_default(None) and await repo.get_default() is None       # Hisar şablonu
        renamed = await repo.rename(second.id, "Akdeniz 2026")
        logo = object_key(a, uuid.uuid4())
        with_logo = await repo.set_logo(second.id, logo)
        assert (renamed.name, with_logo.logo_key, with_logo.inventory) == ("Akdeniz 2026", logo, INVENTORY)
        assert (with_logo.object_key, with_logo.sha256, with_logo.size) == (second.object_key, SHA, 1024)
        assert (await repo.set_logo(second.id, None)).logo_key is None
        assert await repo.count() == len((first, second))
    async with tenant_session(app_sessions, b) as s:                               # B, A'nın kimliğini bulamaz
        other = PgTemplateRepository(s, b)
        assert await other.get(first.id) is None and await other.rename(first.id, "x") is None
        assert await other.set_logo(first.id, None) is None and not await other.set_default(first.id)
        assert not await other.delete(first.id) and await other.count() == 0
    async with tenant_session(app_sessions, a) as s:
        repo = PgTemplateRepository(s, a)
        assert await repo.delete(first.id) and not await repo.delete(first.id)     # ikinci silme: yok
        assert [t.id for t in await repo.list()] == [second.id]


async def test_migration_round_trips(migrated, owner_engine, app_sessions, pair, tenants):
    """Göç 0121 geri alınır (tablo gider, öncekiler kalır) ve yeniden kurulur (RLS + FORCE + politika + dizin)."""
    await owner_engine.dispose()                          # havuzdaki bağlantı DROP TABLE kilidini bekletmesin
    try:
        _alembic(migrated, "downgrade", "0120")
        async with owner_engine.connect() as conn:
            assert (await conn.execute(text("SELECT to_regclass('presentation_templates')"))).scalar() is None
            assert (await conn.execute(text("SELECT to_regclass('web_search_usage')"))).scalar() is not None
        await owner_engine.dispose()
    finally:
        _alembic(migrated, "upgrade", "head")
    async with owner_engine.connect() as conn:
        row = (await conn.execute(text(
            "SELECT c.relrowsecurity AND c.relforcerowsecurity, "
            "(SELECT count(*) FROM pg_policy p WHERE p.polrelid = c.oid), "
            "to_regclass('presentation_templates_default') IS NOT NULL "
            "FROM pg_class c WHERE c.relname = 'presentation_templates'"))).one()
    await owner_engine.dispose()
    assert tuple(row) == (True, 1, True)
    await _seed(app_sessions, pair[0])                                             # yeniden kurulan tablo çalışır
    for seeded in tenants.values():                       # göç turu paylaşılan tohumun satırlarını düşürdü (test_rls)
        await seed_presentation_template(app_sessions, seeded["tenant"])
        await seed_general_link(app_sessions, seeded["tenant"])
