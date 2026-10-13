"""Sohbet geri bildirimi (göç 0026, ADR-036): kurum ayrımı RLS'te; paylaşılmayanın içeriği yok (CHECK);
konuşma silinince geri bildirim ve paylaşılan içerik de silinir; içerik hata ayıklama rolüne kapalı."""
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from portal_api.domain.conversation import Target
from portal_api.domain.feedback import FeedbackInput
from portal_api.repositories.conversations import PgConversationRepository
from portal_api.repositories.feedback import PgFeedbackRepository

from .test_conversations import _new


async def test_feedback_lifecycle_and_isolation(app_engine, tenants):
    acme, globex = tenants["acme"], tenants["globex"]
    conv = await _new(app_engine, acme)
    target = Target("assistant", acme["assistant"])
    sessions = async_sessionmaker(app_engine)
    async with tenant_session(sessions, acme["tenant"]) as s:
        repo = PgFeedbackRepository(s, acme["tenant"])
        await repo.upsert(acme["user"], conv.id, 1, target, FeedbackInput(-1, "wrong", "not", True),
                          "Yıllık izin kaç gün?", "On dört gün [1].", [{"n": 1, "filename": "izin.md"}])
        (c,) = await repo.candidates(acme["assistant"], 10)
        assert (c.question, c.status, c.sources) == ("Yıllık izin kaç gün?", "pending", [{"n": 1, "filename": "izin.md"}])
        sat = await repo.satisfaction(acme["assistant"], c.created_at.replace(year=2000), c.created_at.replace(year=2100))
        assert (sat.down, sat.reasons, sat.pending_candidates) == (1, {"wrong": 1}, 1)
        # paylaşım kapanınca içerik silinir, aday düşer
        await repo.upsert(acme["user"], conv.id, 1, target, FeedbackInput(1, None, None, False), None, None, [])
        assert await repo.candidates(acme["assistant"], 10) == []
        assert (await repo.for_conversation(acme["user"], conv.id))[1].rating == 1
    async with tenant_session(sessions, globex["tenant"]) as s:          # RLS
        assert (await s.execute(text("SELECT count(*) FROM message_feedback"))).scalar() == 0
    async with tenant_session(sessions, acme["tenant"]) as s:            # konuşma silinince CASCADE
        assert await PgConversationRepository(s, acme["tenant"]).delete(acme["user"], conv.id)
    async with tenant_session(sessions, acme["tenant"]) as s:
        assert (await s.execute(text("SELECT count(*) FROM message_feedback WHERE tenant_id = :t "
                                     "AND conversation_id = :c"), {"t": acme["tenant"], "c": conv.id})).scalar() == 0


async def test_unshared_feedback_cannot_hold_content(app_engine, tenants):
    acme = tenants["acme"]
    conv = await _new(app_engine, acme)
    with pytest.raises(IntegrityError):
        async with tenant_session(async_sessionmaker(app_engine), acme["tenant"]) as s:
            await s.execute(text("""
                INSERT INTO message_feedback (tenant_id, conversation_id, seq, user_id, assistant_id, rating,
                                              shared, shared_question)
                VALUES (:t, :c, 1, :u, :a, 1, false, 'sızıntı')"""),
                {"t": acme["tenant"], "c": conv.id, "u": acme["user"], "a": acme["assistant"]})


async def test_debug_role_cannot_read_feedback(ro_engine):
    with pytest.raises(DBAPIError, match="permission denied"):
        async with ro_engine.connect() as conn:
            await conn.execute(text("SELECT shared_question FROM message_feedback"))


async def test_ops_health_carries_only_satisfaction_counts(app_engine, ops_engine, tenants):
    """Operatör (göç 0027): kurumlar arası 👍 / 👎 sayısı; neden, not, içerik dönmez."""
    from datetime import UTC, datetime, timedelta

    from agent_service.adapters.run_log_db import DbRunLog

    from .test_assistant_runs import _run

    acme = tenants["acme"]
    conv = await _new(app_engine, acme)
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    old = datetime.now(UTC) - timedelta(days=30)        # diğer testlerin günlük penceresine girmesin
    await DbRunLog(sessions).record(acme["tenant"], _run(slug="dokuman", started=old))
    async with tenant_session(sessions, acme["tenant"]) as s:
        await PgFeedbackRepository(s, acme["tenant"]).upsert(
            acme["user"], conv.id, 1, Target("assistant", acme["assistant"]),
            FeedbackInput(-1, "wrong", "gizli not", True), "soru", "cevap", [])
    since = old - timedelta(days=1)
    async with ops_engine.connect() as conn:
        rows = (await conn.execute(text("SELECT * FROM assistant_ops_health(:s)"), {"s": since})).mappings().all()
    (row,) = [r for r in rows if r["tenant_id"] == acme["tenant"] and r["assistant_slug"] == "dokuman"]
    assert (row["liked"], row["disliked"]) == (0, 1)
    assert not {"reason", "note", "shared_question", "shared_answer"} & set(row.keys())
