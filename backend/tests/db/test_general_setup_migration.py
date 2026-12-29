"""Göç 0138 ve 0139 (IKK): var olan kurumlar bir kez işaretlenir. Satırsız, boş ve hazır metinli kurum `reminder`,
kendi metnini yazan `done`; askıdaki kurum da öyle; onay bekleyen ve kurulan kurum `pending` kalır ve satır açılmaz.
Var olan satırın metni, değiştireni ve zamanı aynı; FORCE iki yönde açık; geri alma sütunları ve tabloyu kaldırır,
yeniden yükseltince aynı sonuç çıkar. Göçün metni kodun varsayılanıyla aynı."""
import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import make_engine, tenant_session
from modules.studio.contract import GeneralAssistantSettings, GeneralSetupState
from tests.fixtures.db import _alembic, _url, restore_head

DEFAULT, OWN = GeneralAssistantSettings().instructions, "Resmi yaz."
AT = datetime(2026, 1, 2, 3, 4, tzinfo=UTC)
# ad → (kurum durumu, göçten önceki talimat ya da None: satırsız, beklenen işaret ya da None: satır açılmaz)
STATES = {"satirsiz": ("active", None, "reminder"), "bos": ("active", "", "reminder"),
          "hazir": ("active", DEFAULT, "reminder"), "kendi": ("active", OWN, "done"),
          "askida-satirsiz": ("suspended", None, "reminder"), "askida-kendi": ("suspended", OWN, "done"),
          "bekleyen": ("pending_approval", None, None), "kurulan": ("provisioning", None, None),
          "kurulan-satirli": ("provisioning", OWN, "pending")}


@pytest.fixture
async def superuser(migrated):
    engine = make_engine(_url(migrated, "hisar"))
    yield engine
    await engine.dispose()


@pytest.fixture
async def states(superuser):
    ids = {name: uuid.uuid4() for name in STATES}
    async with superuser.begin() as conn:
        for name, tenant in ids.items():
            await conn.execute(text("INSERT INTO tenants (id, name, slug, status) VALUES (:i, :s, :s, :st)"),
                               {"i": tenant, "s": f"ikk-{name}-{tenant.hex[:6]}", "st": STATES[name][0]})
    yield ids
    async with superuser.begin() as conn:
        await conn.execute(text("DELETE FROM tenants WHERE id = ANY(:ids)"), {"ids": list(ids.values())})


async def _rows(superuser, ids) -> dict[str, tuple]:
    names = {tenant: name for name, tenant in ids.items()}
    async with superuser.connect() as conn:
        rows = await conn.execute(text("SELECT tenant_id, instructions, changed_by, setup_state, name, avatar, "
                                       "changed_at = :at AS kept FROM tenant_general_assistant "
                                       "WHERE tenant_id = ANY(:ids)"), {"ids": list(names), "at": AT})
        return {names[r.tenant_id]: tuple(r)[1:] for r in rows}


async def _security(conn_engine, table: str) -> tuple[bool, bool]:
    async with conn_engine.connect() as conn:
        return tuple((await conn.execute(text("SELECT relrowsecurity, relforcerowsecurity FROM pg_class "
                                              "WHERE oid = CAST(:t AS regclass)"), {"t": table})).one())


async def test_existing_tenants_are_marked_once_and_round_trip(migrated, owner_engine, app_engine, superuser, tenants,
                                                               states):
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    expected = {name: ((DEFAULT, None, mark, None, None, False) if before is None
                       else (before, "sahip@kurum.test", mark, None, None, True))
                for name, (_, before, mark) in STATES.items() if mark is not None}
    try:
        _alembic(migrated, "downgrade", "0137")
        for name, (_, before, _mark) in STATES.items():
            if before is not None:
                async with tenant_session(sessions, states[name]) as s:
                    await s.execute(text("INSERT INTO tenant_general_assistant (tenant_id, instructions, changed_by, "
                                         "changed_at) VALUES (:t, :i, 'sahip@kurum.test', :at)"),
                                    {"t": states[name], "i": before, "at": AT})
        _alembic(migrated, "upgrade", "0138")
        assert await _rows(superuser, states) == expected
        assert await _security(owner_engine, "tenant_general_assistant") == (True, True)
        _alembic(migrated, "downgrade", "0137")
        assert await _security(owner_engine, "tenant_general_assistant") == (True, True)
        async with superuser.connect() as conn:                              # açılan satırlar kalır, sütunlar gider
            assert (await conn.execute(text("SELECT count(*) FROM tenant_general_assistant WHERE tenant_id = ANY(:i)"),
                                       {"i": list(states.values())})).scalar() == len(expected)
            assert (await conn.execute(text("SELECT count(*) FROM information_schema.columns WHERE table_name = "
                                            "'tenant_general_assistant' AND column_name IN ('name', 'avatar', "
                                            "'setup_state')"))).scalar() == 0
            assert (await conn.execute(text("SELECT to_regclass('tenant_logos')"))).scalar() is None
        _alembic(migrated, "upgrade", "head")
        assert await _rows(superuser, states) == expected
        assert await _security(owner_engine, "tenant_logos") == (True, True)
    finally:
        await restore_head(migrated, async_sessionmaker(owner_engine), tenants)


async def test_column_values_and_checks(superuser, states):
    """Sütunun değerleri sözleşmenin `GeneralSetupState`'i; ad ve simge biçimi veritabanında da sınırlı."""
    write = ("INSERT INTO tenant_general_assistant (tenant_id, {c}) VALUES (:t, :v) "
             "ON CONFLICT (tenant_id) DO UPDATE SET {c} = EXCLUDED.{c}")
    good = [("setup_state", s.value) for s in GeneralSetupState] + [("name", "ğ" * 40), ("avatar", "preset:spark-navy")]
    bad = [("setup_state", "bitti"), ("name", ""), ("name", "a" * 41), ("avatar", "upload"), ("avatar", "preset:X")]
    for column, value in good:
        async with superuser.begin() as conn:
            await conn.execute(text(write.format(c=column)), {"t": states["bekleyen"], "v": value})
    for column, value in bad:
        with pytest.raises(Exception, match="check constraint"):
            async with superuser.begin() as conn:
                await conn.execute(text(write.format(c=column)), {"t": states["bekleyen"], "v": value})
