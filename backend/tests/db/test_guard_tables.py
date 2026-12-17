"""guard tabloları gerçek Postgres'te (göç 0115, KS adım 4): her kiracı tablosunda başka kurumun satırı görünmez ve
yazılamaz (RLS + FORCE, `test_rls`'in kuralları burada: paylaşılan `TENANT_TABLES` tohumuna yaslanılmaz); kurum başına
tek varsayılan profil ve büyük / küçük harf duyarsız tekil ad; `tenant_guardrails` → varsayılan profil veri göçü (açık,
kapalı, satırsız); göç geri alınıp yeniden kurulur; model seçimi geçmişi yalnızca eklenir. Depolar
(`modules/guard/adapters/pg_*`) aynı testlerde."""
import json
import uuid
from datetime import date

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import make_engine, tenant_session
from modules.guard.adapters.pg_activity import PgActivityRepository
from modules.guard.adapters.pg_floors import PgFloorRepository
from modules.guard.adapters.pg_profiles import PgProfileRepository
from modules.guard.adapters.pg_settings import PgModelChanges
from modules.guard.ports import ActivityKey, ProfileNameTakenError
from tests.fixtures.db import _alembic, _seed_late, _url

DAY = date(2026, 12, 9)
GUARD_TENANT_TABLES = ("guard_profiles", "guard_floors", "guard_activity")
CATEGORIES = ("prompt_attack", "insult", "hate", "threat", "self_harm", "sexual", "special_category")
POLICY = {"mode": "monitor", "refusal": None, "rules": {"custom": []}}


@pytest.fixture
async def superuser_engine(migrated):
    """RLS'i atlayan rol: yalnızca test kurumu açmak ve temizlemek için (uygulama asla bununla bağlanmaz)."""
    engine = make_engine(_url(migrated, "hisar"))
    yield engine
    await engine.dispose()


@pytest.fixture
async def pair(superuser_engine):
    """Bu dosyaya ait iki taze kurum (paylaşılan tohumdaki varsayılan profille çakışmaz); sonda kaskatla silinir."""
    ids = [uuid.uuid4(), uuid.uuid4()]
    async with superuser_engine.begin() as conn:
        for i in ids:
            await conn.execute(text("INSERT INTO tenants (id, name, slug, status) VALUES (:i, :s, :s, 'active')"),
                               {"i": i, "s": f"ks-{i.hex[:10]}"})
    yield ids
    async with superuser_engine.begin() as conn:
        await conn.execute(text("DELETE FROM tenants WHERE id = ANY(:i)"), {"i": ids})


async def _seed(sessions, tenant: uuid.UUID) -> None:
    async with tenant_session(sessions, tenant) as s:
        profile = await PgProfileRepository(s, tenant).create("Varsayılan", POLICY, is_default=True, actor=None)
        await PgFloorRepository(s, tenant).save({"custom": []}, None)
        await PgActivityRepository(s, tenant).add([ActivityKey(DAY, profile.id, "gateway", "input",
                                                               "entity", "TCKN", "masked")])


@pytest.mark.parametrize("table", GUARD_TENANT_TABLES)
async def test_rls_hides_and_rejects_other_tenants_rows(app_engine, app_sessions, pair, table):
    a, b = pair
    await _seed(app_sessions, a)
    await _seed(app_sessions, b)
    async with app_engine.connect() as conn:                                       # bağlamsız: sıfır satır
        assert (await conn.execute(text(f"SELECT count(*) FROM {table}"))).scalar() == 0
    async with tenant_session(app_sessions, a) as s:                               # yalnızca kendi satırı
        seen = set((await s.execute(text(f"SELECT DISTINCT tenant_id FROM {table} "
                                         "WHERE tenant_id = ANY(:i)"), {"i": pair})).scalars())
    assert seen == {a}
    async with tenant_session(app_sessions, a) as s:                               # başkasının satırı değişmez
        changed = await s.execute(text(f"UPDATE {table} SET tenant_id = tenant_id WHERE tenant_id = :b"), {"b": b})
        assert changed.rowcount == 0
    with pytest.raises(DBAPIError, match="row-level security"):                    # başkası adına yazılamaz
        async with tenant_session(app_sessions, a) as s:
            await s.execute(text(f"UPDATE {table} SET tenant_id = :b WHERE tenant_id = :a"), {"a": a, "b": b})


async def test_tables_are_forced_and_hidden_from_read_only_role(owner_engine, ro_engine):
    async with owner_engine.connect() as conn:
        rows = (await conn.execute(text("SELECT relname, relrowsecurity AND relforcerowsecurity FROM pg_class "
                                        "WHERE relname = ANY(:t)"), {"t": list(GUARD_TENANT_TABLES)})).all()
    assert dict(rows) == dict.fromkeys(GUARD_TENANT_TABLES, True)
    for table in GUARD_TENANT_TABLES:
        with pytest.raises(DBAPIError, match="permission denied"):
            async with ro_engine.connect() as conn:
                await conn.execute(text(f"SELECT 1 FROM {table}"))


async def test_one_default_per_tenant_and_case_insensitive_names(app_sessions, pair):
    a, b = pair
    async with tenant_session(app_sessions, a) as s:
        repo = PgProfileRepository(s, a)
        first = await repo.create("Kurum", POLICY, is_default=True, actor=None)
        with pytest.raises(IntegrityError, match="guard_profiles_default"):        # UNIQUE (tenant_id) WHERE is_default
            async with s.begin_nested():
                await s.execute(text("INSERT INTO guard_profiles (tenant_id, name, is_default, policy) "
                                     "VALUES (:t, 'İkinci', true, '{}')"), {"t": a})
        with pytest.raises(ProfileNameTakenError):
            await repo.create("KURUM", POLICY, is_default=False, actor=None)
        second = await repo.create("Çağrı merkezi", POLICY, is_default=False, actor=None)
        assert await repo.set_default(second.id)
        assert (await repo.get_default()) == await repo.get(second.id)
        assert not (await repo.get(first.id)).is_default
        assert [p.name for p in await repo.list()] == ["Çağrı merkezi", "Kurum"]
        with pytest.raises(ProfileNameTakenError):
            await repo.update(second.id, "kurum", POLICY, None)
        assert await repo.count() == 2
    async with tenant_session(app_sessions, b) as s:                               # başka kurum aynı adı alabilir
        other = PgProfileRepository(s, b)
        await other.create("Kurum", POLICY, is_default=True, actor=None)
        assert not await other.exists(first.id)                                    # başkasının profili yok sayılır
        assert await other.get(first.id) is None and not await other.set_default(first.id)
        assert not await other.delete(first.id)
    async with tenant_session(app_sessions, a) as s:
        assert await PgProfileRepository(s, a).delete(first.id)


async def test_floor_and_activity_repositories(app_sessions, pair):
    a, _ = pair
    profile, today = uuid.uuid4(), DAY
    key = ActivityKey(today, profile, "api", "output", "category", "insult", "flagged")
    async with tenant_session(app_sessions, a) as s:
        floors = PgFloorRepository(s, a)
        assert await floors.get() is None
        await floors.save({"input": {"threat": "block"}}, None)
        saved = await floors.save({"input": {"threat": "flag"}}, None)
        assert (await floors.get()) == saved and saved.rules == {"input": {"threat": "flag"}}
        activity = PgActivityRepository(s, a)
        await activity.add([key, key])
        await activity.add([key])
        await activity.add([])
        counts = await activity.since(today)
    assert [(c.key, c.count) for c in counts] == [(key, 3)]


async def test_model_changes_append_only_latest_wins(ops_engine, app_engine):
    async with async_sessionmaker(ops_engine)() as s, s.begin():
        log = PgModelChanges(s)
        await log.record("hisar-qwen3-32b", "ops:test@hisar.test")
        await log.record(None, "ops:test@hisar.test")
    async with async_sessionmaker(app_engine)() as s:                              # uygulama rolü okur
        latest = await PgModelChanges(s).latest()
    assert latest is not None and latest.judge_model is None and latest.changed_by == "ops:test@hisar.test"
    async with async_sessionmaker(ops_engine)() as s:                              # ops konsolu geçmişi (adım 10)
        recent = await PgModelChanges(s).recent(2)
    assert [c.judge_model for c in recent] == [None, "hisar-qwen3-32b"]
    for engine, sql in ((ops_engine, "UPDATE guard_model_changes SET judge_model = 'x'"),
                        (ops_engine, "DELETE FROM guard_model_changes"),
                        (app_engine, "INSERT INTO guard_model_changes (judge_model, changed_by) VALUES ('x', 'y')")):
        with pytest.raises(DBAPIError, match="permission denied"):
            async with engine.begin() as conn:
                await conn.execute(text(sql))


async def _profiles(engine, tenant):
    async with tenant_session(async_sessionmaker(engine), tenant) as s:
        return (await s.execute(text("SELECT name, is_default, policy FROM guard_profiles WHERE tenant_id = :t"),
                                {"t": tenant})).all()


async def test_migration_copies_tenant_guardrails_and_round_trips(migrated, owner_engine, superuser_engine, pair,
                                                                  tenants):
    """Açık kurum → enforce, kapalı → monitor, satırsız → profil yok (ilk okumada kurulur); geri alınır, yeniden kurulur.
    Test sonunda şema yine head'de; göçün paylaşılan tohum kurumlarına kurduğu profiller silinir."""
    on, off = pair
    empty = uuid.uuid4()
    settings_on = {"enabled": True, "scan_output": True, "scan_documents": False,
                   "entities": {"tckn": {"enabled": True, "action": "BLOCK"}, "iban": {"enabled": False,
                                                                                       "action": "MASK"}},
                   "custom": [{"kind": "pattern", "label": "Kod", "value": "PRJ-####", "action": "BLOCK"},
                              {"kind": "keyword", "label": "Gizli", "value": "Proje Kartal", "action": "MASK"}]}
    async with superuser_engine.begin() as conn:
        await conn.execute(text("INSERT INTO tenants (id, name, slug, status) VALUES (:i, :s, :s, 'active')"),
                           {"i": empty, "s": f"ks-{empty.hex[:10]}"})
        for tenant, settings in ((on, settings_on), (off, {"enabled": False})):
            await conn.execute(text("INSERT INTO tenant_guardrails (tenant_id, settings, pack_version, updated_by) "
                                    "VALUES (:t, CAST(:s AS jsonb), 1, :u)"),
                               {"t": tenant, "s": json.dumps(settings), "u": on})
    await owner_engine.dispose()                          # havuzdaki bağlantı DROP TABLE kilidini bekletmesin
    try:
        _alembic(migrated, "downgrade", "0114")
        async with owner_engine.connect() as conn:
            assert (await conn.execute(text("SELECT to_regclass('guard_profiles')"))).scalar() is None
        await owner_engine.dispose()
        _alembic(migrated, "upgrade", "head")
        [(name, is_default, policy)] = await _profiles(owner_engine, on)
        assert (name, is_default) == ("Kurum varsayılanı", True)
        assert policy == {
            "mode": "enforce", "refusal": None,
            "rules": {"input": dict.fromkeys(CATEGORIES, "off"), "output": dict.fromkeys(CATEGORIES, "off"),
                      "entities": {"tckn": {"enabled": True, "action": "block"},
                                   "iban": {"enabled": False, "action": "mask"}},
                      "custom": [{"kind": "pattern", "label": "Kod", "value": "PRJ-####", "action": "block"},
                                 {"kind": "keyword", "label": "Gizli", "value": "Proje Kartal", "action": "mask"}],
                      "topics": [], "scan_output": True, "scan_documents": False}}
        [(_, _, closed)] = await _profiles(owner_engine, off)
        assert closed["mode"] == "monitor"
        assert (closed["rules"]["entities"], closed["rules"]["custom"]) == ({}, [])
        assert (closed["rules"]["scan_output"], closed["rules"]["scan_documents"]) == (False, True)
        assert await _profiles(owner_engine, empty) == []
        async with owner_engine.connect() as conn:                            # eski tablo yine FORCE
            forced = (await conn.execute(text("SELECT relforcerowsecurity FROM pg_class "
                                              "WHERE relname = 'tenant_guardrails'"))).scalar_one()
        assert forced is True
    finally:
        await owner_engine.dispose()
        _alembic(migrated, "upgrade", "head")
        async with superuser_engine.begin() as conn:
            await conn.execute(text("DELETE FROM tenants WHERE id = :i"), {"i": empty})
            await conn.execute(text("DELETE FROM guard_profiles WHERE tenant_id = ANY(:i)"),
                               {"i": [t["tenant"] for t in tenants.values()]})
        for seeded in tenants.values():                   # göç turu paylaşılan en yeni tablo tohumunu düşürdü (test_rls)
            await _seed_late(async_sessionmaker(superuser_engine), seeded["tenant"])
