"""Genel asistan (göç 0028, ADR-037): kurum ayarı RLS'li ve satır yoksa varsayılan; agent-service aynı ayarı okur;
`general` konuşması asistan / koleksiyon kimliği taşımaz; hedefsiz geri bildirim olur; geçmiş hedef adlarıyla.
GY (göç 0122): anahtarların kod varsayılanı sütun varsayılanıyla aynı; genel sohbete bağlı koleksiyonlar RLS'li
(USING + WITH CHECK), kurum başına, hisar_ro'ya kapalı, uygulama rolünde UPDATE yok. Göç 0123 (göç B):
`plan_mode_allowed` aynı varsayılan eşitliğine girer; geri alınınca sütun düşer, yeniden kurulunca satırlı kurum
varsayılanı (açık) görür. Göç 0124 (göç C): `charts`, `presentations` için aynısı; geri alma 0123'ü korur. Göç 0125
(RE): `reasoning_effort` boş olabilir, varsayılansız (kodda None ile aynı: mevcut kurum boş görür, gönderilmez), değer
kümesi dışı yazılamaz; geri alma yalnızca onu düşürür (0124 kalır), yeniden kurulunca satırlı kurum boş görür. Göç
0137 (AHD2): boş talimata varsayılan metin yazılır, kurumun kendi metni ve satırsız kurum değişmez."""
import dataclasses
import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import make_engine, tenant_session
from modules.conversations.adapters.pg_conversations import PgConversationRepository
from modules.conversations.adapters.pg_feedback import PgFeedbackRepository
from modules.conversations.contract import GENERAL, FeedbackInput, StoredMessage, Target
from modules.inference.contract import ReasoningEffort
from modules.studio.adapters.pg_general_assistant import PgGeneralAssistantRepository
from modules.studio.contract import GeneralAssistantSettings, GeneralAssistantSetup, GeneralSwitch
from tests.fixtures.db import _alembic, _url, restore_head


def _enabled_and_instructions(setup: GeneralAssistantSetup) -> tuple[bool, str]:
    return setup.settings.enabled, setup.settings.instructions


async def _forget(sessions, tenant: uuid.UUID) -> None:
    async with tenant_session(sessions, tenant) as s:
        await s.execute(text("DELETE FROM tenant_general_assistant WHERE tenant_id = :t"), {"t": tenant})


async def test_settings_default_save_isolation_and_agent_store(app_engine, tenants):
    from modules.studio.adapters.pg_assistant_catalog import PgAssistantCatalog

    acme, globex = tenants["acme"], tenants["globex"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    store = PgAssistantCatalog(sessions)
    default = (True, GeneralAssistantSettings().instructions)
    for tenant in (acme["tenant"], globex["tenant"]):                            # öteki testlerin satırı kalmasın
        await _forget(sessions, tenant)
    assert _enabled_and_instructions(await store.general_settings(acme["tenant"])) == default      # satırsız
    async with tenant_session(sessions, acme["tenant"]) as s:
        repo = PgGeneralAssistantRepository(s, acme["tenant"])
        assert (await repo.get()).enabled is True
        await repo.save(enabled=False, instructions="Resmi yaz.", actor="sahip@acme.test")
        await repo.save(enabled=False, instructions="Resmi ve kısa yaz.", actor="sahip@acme.test")        # upsert
        got = await repo.get()
        assert (got.enabled, got.instructions, got.changed_by) == (False, "Resmi ve kısa yaz.", "sahip@acme.test")
    assert _enabled_and_instructions(await store.general_settings(acme["tenant"])) == (False, "Resmi ve kısa yaz.")
    assert _enabled_and_instructions(await store.general_settings(globex["tenant"])) == default      # RLS
    async with tenant_session(sessions, globex["tenant"]) as s:
        assert (await s.execute(text("SELECT count(*) FROM tenant_general_assistant"))).scalar() == 0
    async with tenant_session(sessions, acme["tenant"]) as s:                    # kurum alanı silip kaydeder (AHD2)
        repo = PgGeneralAssistantRepository(s, acme["tenant"])
        await repo.save(enabled=True, instructions="", actor="test")
        assert (await repo.get()).instructions == ""                             # portal: varsayılana dönmez
    assert _enabled_and_instructions(await store.general_settings(acme["tenant"])) == (True, "")    # ajan da
    await _forget(sessions, acme["tenant"])                                      # öteki testler varsayılanı görsün


async def _rows(sessions, ids: dict[str, uuid.UUID]) -> dict[str, tuple | None]:
    found = {}
    for state, tenant in ids.items():
        async with tenant_session(sessions, tenant) as s:
            row = (await s.execute(text("SELECT instructions, changed_by, changed_at FROM tenant_general_assistant "
                                        "WHERE tenant_id = :t"), {"t": tenant})).first()
        found[state] = tuple(row) if row else None
    return found


async def _rls(owner_engine) -> tuple[bool, bool]:
    async with owner_engine.connect() as conn:
        return tuple((await conn.execute(text("SELECT relrowsecurity, relforcerowsecurity FROM pg_class "
                                              "WHERE oid = 'tenant_general_assistant'::regclass"))).one())


@pytest.fixture
async def states(migrated):
    """Göç testinin dört taze kurumu (talimat durumu → kimlik); süper kullanıcı açar, sonda kaskatla siler."""
    ids = {state: uuid.uuid4() for state in ("satirsiz", "bos", "kendi", "varsayilan")}
    engine = make_engine(_url(migrated, "hisar"))
    async with engine.begin() as conn:
        for state, tenant in ids.items():
            await conn.execute(text("INSERT INTO tenants (id, name, slug, status) VALUES (:i, :s, :s, 'active')"),
                               {"i": tenant, "s": f"ahd2-{state}-{tenant.hex[:6]}"})
    yield ids
    async with engine.begin() as conn:
        await conn.execute(text("DELETE FROM tenants WHERE id = ANY(:ids)"), {"ids": list(ids.values())})
    await engine.dispose()


async def test_default_instructions_migration_in_both_directions(migrated, owner_engine, app_engine, tenants, states):
    """Göç 0137 (AHD2 kaydı §7 şart 2, §8 not 3), dört kurumla: satırsız, boş, kendi metni, varsayılanla aynı metin.
    Geri alma yalnızca varsayılan metni boşaltır, yükseltme yalnızca boşu doldurur; satır açılmaz, `changed_by` ve
    `changed_at` aynı kalır, FORCE her iki yönde açık. Göçün metni kodun varsayılanıyla aynı."""
    default, own, at = GeneralAssistantSettings().instructions, "Resmi yaz.", datetime(2026, 1, 2, 3, 4, tzinfo=UTC)
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    write = text("INSERT INTO tenant_general_assistant (tenant_id, instructions, changed_by, changed_at) "
                 "VALUES (:t, :i, 'sahip@kurum.test', :at) "
                 "ON CONFLICT (tenant_id) DO UPDATE SET instructions = EXCLUDED.instructions")

    async def put(state: str, instructions: str) -> None:
        async with tenant_session(sessions, states[state]) as s:
            await s.execute(write, {"t": states[state], "i": instructions, "at": at})

    def expected(**texts: str) -> dict[str, tuple | None]:
        return {"satirsiz": None} | {state: (value, "sahip@kurum.test", at) for state, value in texts.items()}
    try:
        for state, value in (("bos", ""), ("kendi", own), ("varsayilan", default)):
            await put(state, value)
        _alembic(migrated, "downgrade", "0136")
        assert await _rows(sessions, states) == expected(bos="", kendi=own, varsayilan="")
        assert await _rls(owner_engine) == (True, True)
        await put("varsayilan", default)                                 # göçten önce aynı metni kendisi yazmış kurum
        _alembic(migrated, "upgrade", "0137")
        assert await _rows(sessions, states) == expected(bos=default, kendi=own, varsayilan=default)
        assert await _rls(owner_engine) == (True, True)
    finally:
        await restore_head(migrated, async_sessionmaker(owner_engine), tenants)


async def test_switch_defaults_equal_column_defaults(owner_engine):
    """Varsayılan iki yerde (satırsız kurum: dataclass; satırlı kurum: sütun DEFAULT); ikisi aynı olmalı (TN4)."""
    async with owner_engine.connect() as conn:
        rows = (await conn.execute(text("""
            SELECT column_name, column_default, is_nullable FROM information_schema.columns
             WHERE table_schema = 'public' AND table_name = 'tenant_general_assistant'
               AND column_name = ANY(:names)"""), {"names": [s.value for s in GeneralSwitch]})).all()
    columns = {r.column_name: (r.column_default, r.is_nullable) for r in rows}
    assert columns == {s.value: (str(on).lower(), "NO") for s, on in GeneralAssistantSettings().switches().items()}
    fields = {f.name for f in dataclasses.fields(GeneralAssistantSettings)}
    assert {s.value for s in GeneralSwitch} <= fields                    # ad tek yerde: alan = sütun = anahtar


async def _plan_column(owner_engine) -> tuple[str, str] | None:
    async with owner_engine.connect() as conn:
        row = (await conn.execute(text("""
            SELECT column_default, is_nullable FROM information_schema.columns
             WHERE table_schema = 'public' AND table_name = 'tenant_general_assistant'
               AND column_name = 'plan_mode_allowed'"""))).first()
    return (row.column_default, row.is_nullable) if row else None


async def test_plan_mode_column_downgrades_and_upgrades(migrated, owner_engine, app_engine, tenants):
    """Göç 0123: downgrade sütunu düşürür (0122'deki anahtarlar kalır), upgrade satırlı kuruma varsayılanı (açık)
    verir. Test sonunda şema head'de, kurum varsayılanda."""
    acme = tenants["acme"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    async with tenant_session(sessions, acme["tenant"]) as s:
        await PgGeneralAssistantRepository(s, acme["tenant"]).save(
            enabled=True, instructions="", actor="test", switches={GeneralSwitch.PLAN_MODE_ALLOWED: False})
    try:
        assert await _plan_column(owner_engine) == ("true", "NO")
        _alembic(migrated, "downgrade", "0122")
        assert await _plan_column(owner_engine) is None
        async with tenant_session(sessions, acme["tenant"]) as s:       # 0122'nin anahtarları duruyor
            assert (await s.execute(text("SELECT count(*) FROM tenant_general_assistant WHERE tenant_id = :t "
                                         "AND web_search IS NOT NULL"), {"t": acme["tenant"]})).scalar() == 1
    finally:
        await restore_head(migrated, async_sessionmaker(owner_engine), tenants)
    assert await _plan_column(owner_engine) == ("true", "NO")
    async with tenant_session(sessions, acme["tenant"]) as s:
        assert (await PgGeneralAssistantRepository(s, acme["tenant"]).get()).plan_mode_allowed is True


async def _columns(owner_engine, names: tuple[str, ...]) -> dict[str, tuple[str, str]]:
    async with owner_engine.connect() as conn:
        rows = (await conn.execute(text("""
            SELECT column_name, column_default, is_nullable FROM information_schema.columns
             WHERE table_schema = 'public' AND table_name = 'tenant_general_assistant'
               AND column_name = ANY(:names)"""), {"names": list(names)})).all()
    return {r.column_name: (r.column_default, r.is_nullable) for r in rows}


async def test_chart_presentation_columns_downgrade_and_upgrade(migrated, owner_engine, app_engine, tenants):
    """Göç 0124: downgrade iki sütunu düşürür (0123'ün `plan_mode_allowed`'ı kalır), upgrade satırlı kuruma
    varsayılanı (açık) verir. Test sonunda şema head'de, kurum varsayılanda."""
    acme, names = tenants["acme"], ("charts", "presentations")
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    async with tenant_session(sessions, acme["tenant"]) as s:
        await PgGeneralAssistantRepository(s, acme["tenant"]).save(
            enabled=True, instructions="", actor="test",
            switches={GeneralSwitch.CHARTS: False, GeneralSwitch.PRESENTATIONS: False})
    try:
        assert await _columns(owner_engine, names) == dict.fromkeys(names, ("true", "NO"))
        _alembic(migrated, "downgrade", "0123")
        assert await _columns(owner_engine, names) == {}
        assert await _plan_column(owner_engine) == ("true", "NO")              # göç B'ye dokunmaz
    finally:
        await restore_head(migrated, async_sessionmaker(owner_engine), tenants)
    assert await _columns(owner_engine, names) == dict.fromkeys(names, ("true", "NO"))
    async with tenant_session(sessions, acme["tenant"]) as s:
        got = await PgGeneralAssistantRepository(s, acme["tenant"]).get()
    assert (got.charts, got.presentations) == (True, True)


async def test_general_collections_rls_per_tenant(app_engine, ro_engine, tenants):
    acme, globex = tenants["acme"], tenants["globex"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    linked = uuid.uuid4()                                                # FK yok (ADR-060): kimlik serbest
    async with tenant_session(sessions, acme["tenant"]) as s:
        repo = PgGeneralAssistantRepository(s, acme["tenant"])
        seeded = await repo.collection_ids()                             # paylaşılan tohumun bağı (test_rls)
        await repo.set_collections((acme["collection"], linked))
    try:
        async with tenant_session(sessions, acme["tenant"]) as s:
            assert set(await PgGeneralAssistantRepository(s, acme["tenant"]).collection_ids()) == {
                acme["collection"], linked}
        async with tenant_session(sessions, globex["tenant"]) as s:      # başka kurum görmez (yalnızca kendi tohumu)
            assert not {acme["collection"], linked} & set(
                await PgGeneralAssistantRepository(s, globex["tenant"]).collection_ids())
            assert (await s.execute(text("SELECT count(*) FROM general_assistant_collections WHERE tenant_id <> :t"),
                                    {"t": globex["tenant"]})).scalar() == 0
        async with app_engine.connect() as conn:                         # bağlamsız: sıfır satır
            assert (await conn.execute(text("SELECT count(*) FROM general_assistant_collections"))).scalar() == 0
        with pytest.raises(DBAPIError, match="row-level security"):     # WITH CHECK: başka kurum adına yazılamaz
            async with tenant_session(sessions, acme["tenant"]) as s:
                await s.execute(text("INSERT INTO general_assistant_collections (tenant_id, collection_id) "
                                     "VALUES (:t, :c)"), {"t": globex["tenant"], "c": uuid.uuid4()})
        with pytest.raises(DBAPIError, match="permission denied"):      # bağ yeniden yazılır, güncellenmez
            async with tenant_session(sessions, acme["tenant"]) as s:
                await s.execute(text("UPDATE general_assistant_collections SET collection_id = :c "
                                     "WHERE tenant_id = :t"), {"t": acme["tenant"], "c": uuid.uuid4()})
        with pytest.raises(DBAPIError, match="permission denied"):      # hisar_ro kapalı
            async with ro_engine.connect() as conn:
                await conn.execute(text("SELECT count(*) FROM general_assistant_collections"))
    finally:
        async with tenant_session(sessions, acme["tenant"]) as s:
            await PgGeneralAssistantRepository(s, acme["tenant"]).set_collections(seeded)


async def test_general_conversation_feedback_and_named_history(app_engine, tenants):
    acme = tenants["acme"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    async with tenant_session(sessions, acme["tenant"]) as s:
        repo = PgConversationRepository(s, acme["tenant"])
        general = await repo.create(acme["user"], GENERAL, "E-posta taslağı")
        locked = await repo.get(acme["user"], general.id, lock=True)
        await repo.append(locked, [StoredMessage(0, "user", "Taslak yaz"), StoredMessage(0, "assistant", "Tamam")])
        other = await repo.create(acme["user"], Target("assistant", acme["assistant"]), "İzin")
        listed = await repo.list(acme["user"], None, 50)
        assert {(c.target.kind, c.target.id, c.target_name) for c in listed} == {
            ("general", None, None), ("assistant", acme["assistant"], None)}     # ad serviste (M5: JOIN yok, B1)
        assert [c.id for c in await repo.list(acme["user"], GENERAL, 50)] == [general.id]
        await PgFeedbackRepository(s, acme["tenant"]).upsert(acme["user"], general.id, 1, GENERAL,
                                                            FeedbackInput(1, None, None, False), None, None, [])
    async with tenant_session(sessions, acme["tenant"]) as s:                    # general'de kimlik olamaz
        with pytest.raises(IntegrityError):
            await s.execute(text("""
                INSERT INTO conversations (tenant_id, user_id, target_kind, assistant_id, title)
                VALUES (:t, :u, 'general', :a, 'x')"""), {"t": acme["tenant"], "u": acme["user"], "a": acme["assistant"]})
    async with tenant_session(sessions, acme["tenant"]) as s:                   # öteki testlerin sayımları bozulmasın
        repo = PgConversationRepository(s, acme["tenant"])
        for conv in (general, other):
            assert await repo.delete(acme["user"], conv.id)


async def test_feedback_counts_map_targets_to_run_slugs(app_engine, ops_engine, tenants):
    """ADR-038: 👍/👎 koşu özetindeki slug'a sayılır — asistan → slug, koleksiyon → document-assistant, genel →
    general-assistant; kurum raporu ve operatör fonksiyonu aynı eşlemeyi kullanır."""
    from datetime import UTC, datetime, timedelta

    from modules.harness.adapters.pg_run_log import PgRunLog

    from .test_assistant_runs import _run

    acme = tenants["acme"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    old = datetime.now(UTC) - timedelta(days=40)          # öteki testlerin günlük penceresine girmesin
    for slug in ("general-assistant", "document-assistant", "dokuman"):
        await PgRunLog(sessions).record(acme["tenant"], _run(slug=slug, started=old))
    targets = [GENERAL, Target("collection", acme["collection"]), Target("assistant", acme["assistant"])]
    created = []
    async with tenant_session(sessions, acme["tenant"]) as s:
        repo, feedback = PgConversationRepository(s, acme["tenant"]), PgFeedbackRepository(s, acme["tenant"])
        for i, target in enumerate(targets):
            conv = await repo.create(acme["user"], target, f"t{i}")
            created.append(conv)
            locked = await repo.get(acme["user"], conv.id, lock=True)
            await repo.append(locked, [StoredMessage(0, "user", "s"), StoredMessage(0, "assistant", "c")])
            await feedback.upsert(acme["user"], conv.id, 1, target, FeedbackInput(-1 if i else 1, None, None, False),
                                  None, None, [])
        window = (datetime.now(UTC) - timedelta(hours=1), datetime.now(UTC) + timedelta(hours=1))
        slugs = {acme["assistant"]: "dokuman"}            # asistan kısa adı studio'dan (çağıran verir, M5)
        before = await feedback.counts_by_slug(*window, slugs)
    # Eşleme farkla doğrulanır: öteki testlerin bu kurumda bıraktığı geri bildirim sayımı bozmaz
    async with tenant_session(sessions, acme["tenant"]) as s:
        await PgFeedbackRepository(s, acme["tenant"]).delete(acme["user"], created[0].id, 1)
        after = await PgFeedbackRepository(s, acme["tenant"]).counts_by_slug(*window, slugs)
    assert before["general-assistant"][0] - after.get("general-assistant", (0, 0))[0] == 1
    assert before["document-assistant"][1] >= 1 and before["dokuman"][1] >= 1
    async with ops_engine.connect() as conn:
        rows = (await conn.execute(text("SELECT * FROM assistant_ops_health(:s)"),
                                   {"s": old - timedelta(days=1)})).mappings().all()
    mine = {r["assistant_slug"]: (r["liked"], r["disliked"]) for r in rows if r["tenant_id"] == acme["tenant"]}
    assert mine["general-assistant"] == (0, 0) and mine["document-assistant"][1] >= 1   # genel 👍 yukarıda geri çekildi
    async with tenant_session(sessions, acme["tenant"]) as s:
        repo = PgConversationRepository(s, acme["tenant"])
        for conv in created:
            await repo.delete(acme["user"], conv.id)


async def test_daily_health_and_ratings_by_slug(app_engine, tenants):
    """Analitik ısı haritası ve 👍/👎 grafiği: koşular gün × slug; geri bildirim slug eşlemesiyle günlük."""
    from datetime import UTC, datetime, timedelta

    from modules.harness.adapters.pg_run_log import PgRunLog
    from modules.harness.adapters.pg_run_stats import PgAssistantRunRepository

    from .test_assistant_runs import _run

    acme = tenants["acme"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    old = datetime.now(UTC) - timedelta(days=50)
    await PgRunLog(sessions).record(acme["tenant"], _run(slug="isi-haritasi", started=old))
    await PgRunLog(sessions).record(acme["tenant"], _run(slug="isi-haritasi", started=old, outcome="not_found"))
    async with tenant_session(sessions, acme["tenant"]) as s:
        rows = await PgAssistantRunRepository(s, acme["tenant"]).daily(old.date(), old.date(), "isi-haritasi",
                                                                       timezone="UTC")
        assert [(r["day"], r["runs"], r["not_found"], r["errors"]) for r in rows] == [(old.date(), 2, 1, 0)]
        repo, feedback = PgConversationRepository(s, acme["tenant"]), PgFeedbackRepository(s, acme["tenant"])
        conv = await repo.create(acme["user"], GENERAL, "x")
        locked = await repo.get(acme["user"], conv.id, lock=True)
        await repo.append(locked, [StoredMessage(0, "user", "s"), StoredMessage(0, "assistant", "c")])
        await feedback.upsert(acme["user"], conv.id, 1, GENERAL, FeedbackInput(-1, "wrong", None, False),
                              None, None, [])
        window = (datetime.now(UTC) - timedelta(hours=1), datetime.now(UTC) + timedelta(hours=1))
        days = await feedback.ratings_daily("general-assistant", *window, timezone="UTC")
        assert days and days[-1][2] >= 1
        sat = await feedback.satisfaction_by_slug("general-assistant", *window)
        assert sat.down >= 1 and sat.reasons.get("wrong", 0) >= 1 and sat.pending_candidates == 0
        assert await repo.delete(acme["user"], conv.id)


async def test_health_report_day_and_totals_from_tenant_timezone(app_engine, tenants):
    """BK D3: rapor günü kurumun diliminde. Kurum saatiyle D 23:30 ve D+1 00:30 koşuları: [D, D] penceresinde asistan
    özeti ve günlük döküm aynı sayıyı verir, gün kurumun günüdür. Memnuniyet (içgörü raporunun çifti): kurum gününün
    sınırlarıyla `satisfaction_by_slug`, `ratings_daily` toplamına eşit. Beklenen gün zoneinfo ile hesaplanır."""
    from datetime import UTC, datetime, time, timedelta
    from types import SimpleNamespace
    from zoneinfo import ZoneInfo

    from apps.shared.views.assistant_health_service import AssistantHealthService
    from apps.shared.views.days import day_bounds, tenant_today
    from apps.shared.wiring.transaction import tenant_scope
    from hisar_core.config import INFRA_DIR
    from hisar_core.limits import load_defaults
    from modules.harness.adapters.pg_run_log import PgRunLog

    from .test_assistant_runs import _run

    tz, acme = "America/New_York", tenants["acme"]
    zone, sessions = ZoneInfo(tz), async_sessionmaker(app_engine, expire_on_commit=False)
    scope = tenant_scope(SimpleNamespace(sessions=sessions, limit_defaults=load_defaults(INFRA_DIR / "limits.toml"),
                                         jobs_client=None))
    async with scope(acme["tenant"]) as uow:
        await uow.tenants.set_timezone(tz)
    try:
        day = tenant_today(tz, datetime.now(UTC)) - timedelta(days=40)
        for at in (datetime.combine(day, time(23, 30), zone), datetime.combine(day + timedelta(days=1), time(0, 30), zone)):
            await PgRunLog(sessions).record(acme["tenant"], _run(slug="gece-yarisi", started=at.astimezone(UTC)))
        report = await AssistantHealthService(scope, 90, lambda: datetime.now(UTC)).report_for_tenant(
            acme["tenant"], day, day, "gece-yarisi")
        assert sum(a.runs for a in report.assistants) == sum(int(d["runs"]) for d in report.daily) == 1
        assert [d["day"] for d in report.daily] == [day]

        async with tenant_session(sessions, acme["tenant"]) as s:
            repo, feedback = PgConversationRepository(s, acme["tenant"]), PgFeedbackRepository(s, acme["tenant"])
            conv = await repo.create(acme["user"], GENERAL, "x")
            locked = await repo.get(acme["user"], conv.id, lock=True)
            await repo.append(locked, [StoredMessage(0, "user", "s"), StoredMessage(0, "assistant", "c")])
            await feedback.upsert(acme["user"], conv.id, 1, GENERAL, FeedbackInput(1, None, None, False), None, None,
                                  [])
            today = tenant_today(tz, datetime.now(UTC))
            bounds = day_bounds(today, today, tz)
            sat = await feedback.satisfaction_by_slug("general-assistant", *bounds)
            days = await feedback.ratings_daily("general-assistant", *bounds, timezone=tz)
            assert (sat.up, sat.down) == (sum(d[1] for d in days), sum(d[2] for d in days)) and sat.up >= 1
            assert {d[0] for d in days} == {today}
            assert await repo.delete(acme["user"], conv.id)
    finally:
        async with scope(acme["tenant"]) as uow:
            await uow.tenants.set_timezone(None)


async def test_reasoning_column_nullable_checked_downgrades_and_upgrades(migrated, owner_engine, app_engine, tenants):
    """Göç 0125 (RE): tek sütun, NULL ve varsayılansız (dataclass None ile aynı); küme dışı değer CHECK'e takılır;
    downgrade yalnızca onu düşürür, upgrade satırlı kurumda boş verir. Test sonunda şema head'de, kurum boş."""
    acme = tenants["acme"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    assert GeneralAssistantSettings().reasoning_effort is None
    async with tenant_session(sessions, acme["tenant"]) as s:
        await PgGeneralAssistantRepository(s, acme["tenant"]).save(
            enabled=True, instructions="", actor="test", reasoning_effort=ReasoningEffort.HIGH, reasoning_set=True)
    try:
        assert await _columns(owner_engine, ("reasoning_effort",)) == {"reasoning_effort": (None, "YES")}
        with pytest.raises(IntegrityError, match="reasoning_effort"):
            async with tenant_session(sessions, acme["tenant"]) as s:
                await s.execute(text("UPDATE tenant_general_assistant SET reasoning_effort = 'cok' "
                                     "WHERE tenant_id = :t"), {"t": acme["tenant"]})
        _alembic(migrated, "downgrade", "0124")
        assert await _columns(owner_engine, ("reasoning_effort",)) == {}
        assert await _columns(owner_engine, ("charts", "presentations")) == dict.fromkeys(
            ("charts", "presentations"), ("true", "NO"))                         # göç C'ye dokunmaz
    finally:
        await restore_head(migrated, async_sessionmaker(owner_engine), tenants)
    assert await _columns(owner_engine, ("reasoning_effort",)) == {"reasoning_effort": (None, "YES")}
    async with tenant_session(sessions, acme["tenant"]) as s:
        assert (await PgGeneralAssistantRepository(s, acme["tenant"]).get()).reasoning_effort is None
