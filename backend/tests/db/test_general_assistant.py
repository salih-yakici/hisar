"""Genel asistan (göç 0028, ADR-037): kurum ayarı RLS'li ve satır yoksa varsayılan; agent-service aynı ayarı okur;
`general` konuşması asistan / koleksiyon kimliği taşımaz; hedefsiz geri bildirim olur; geçmiş hedef adlarıyla."""
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from modules.conversations.adapters.pg_conversations import PgConversationRepository
from modules.conversations.adapters.pg_feedback import PgFeedbackRepository
from modules.conversations.contract import GENERAL, FeedbackInput, StoredMessage, Target
from modules.studio.adapters.pg_general_assistant import PgGeneralAssistantRepository


async def test_settings_default_save_isolation_and_agent_store(app_engine, tenants):
    from modules.studio.adapters.pg_assistant_catalog import PgAssistantCatalog

    acme, globex = tenants["acme"], tenants["globex"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    store = PgAssistantCatalog(sessions)
    assert await store.general(acme["tenant"]) == (True, "")                     # satır yok: açık, talimatsız
    async with tenant_session(sessions, acme["tenant"]) as s:
        repo = PgGeneralAssistantRepository(s, acme["tenant"])
        assert (await repo.get()).enabled is True
        await repo.save(enabled=False, instructions="Resmi yaz.", actor="sahip@acme.test")
        await repo.save(enabled=False, instructions="Resmi ve kısa yaz.", actor="sahip@acme.test")        # upsert
        got = await repo.get()
        assert (got.enabled, got.instructions, got.changed_by) == (False, "Resmi ve kısa yaz.", "sahip@acme.test")
    assert await store.general(acme["tenant"]) == (False, "Resmi ve kısa yaz.")
    assert await store.general(globex["tenant"]) == (True, "")                 # RLS: başka kurumun ayarı değil
    async with tenant_session(sessions, globex["tenant"]) as s:
        assert (await s.execute(text("SELECT count(*) FROM tenant_general_assistant"))).scalar() == 0
    async with tenant_session(sessions, acme["tenant"]) as s:                   # öteki testler varsayılanı görsün
        await PgGeneralAssistantRepository(s, acme["tenant"]).save(enabled=True, instructions="", actor="test")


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
        rows = await PgAssistantRunRepository(s, acme["tenant"]).daily(old.date(), old.date(), "isi-haritasi")
        assert [(r["day"], r["runs"], r["not_found"], r["errors"]) for r in rows] == [(old.date(), 2, 1, 0)]
        repo, feedback = PgConversationRepository(s, acme["tenant"]), PgFeedbackRepository(s, acme["tenant"])
        conv = await repo.create(acme["user"], GENERAL, "x")
        locked = await repo.get(acme["user"], conv.id, lock=True)
        await repo.append(locked, [StoredMessage(0, "user", "s"), StoredMessage(0, "assistant", "c")])
        await feedback.upsert(acme["user"], conv.id, 1, GENERAL, FeedbackInput(-1, "wrong", None, False),
                              None, None, [])
        window = (datetime.now(UTC) - timedelta(hours=1), datetime.now(UTC) + timedelta(hours=1))
        days = await feedback.ratings_daily("general-assistant", *window)
        assert days and days[-1][2] >= 1
        sat = await feedback.satisfaction_by_slug("general-assistant", *window)
        assert sat.down >= 1 and sat.reasons.get("wrong", 0) >= 1 and sat.pending_candidates == 0
        assert await repo.delete(acme["user"], conv.id)
