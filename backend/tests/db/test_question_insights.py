"""Soru konuları (göç 0024, ADR-033): pgvector komşuluğu kurum içinde; soru metni hisar_ro'ya kapalı; kapatınca
saklanan her şey silinir."""
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from modules.conversations.adapters.pg_question_jobs import PgQuestionScope
from modules.conversations.adapters.pg_questions import PgQuestionInsightRepository


def _vec(i: int, j: int = 0, w: float = 0.0) -> list[float]:
    v = [0.0] * 1024
    v[i] = 1.0
    v[j] += w
    return v


async def test_neighbours_and_topics_within_tenant(app_engine, tenants):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    for tenant in (acme, globex):
        async with tenant_session(sessions, tenant) as s:
            repo = PgQuestionInsightRepository(s, tenant)
            await repo.set_enabled(enabled=True, actor="test")
            for k in range(3):
                await repo.capture("ik", f"{k:064x}", f"izin sorusu {k}", not_found=k == 0)
            await repo.capture("ik", f"{9:064x}", "maaş sorusu", not_found=False)
    scope = PgQuestionScope(sessions)
    async with scope(acme) as store:
        pending = await store.unembedded(10)
        for n, (qid, question) in enumerate(pending):
            await store.set_embedding(qid, _vec(1, 2, 0.1 * n) if "izin" in question else _vec(500))
        izin = [qid for qid, q in pending if "izin" in q]
        near = await store.neighbours("ik", izin[0], 0.2, 100)
        assert set(near) == set(izin)                                     # maaş sorusu ve globex dahil değil
        await store.replace_topics("ik", [{"label": "izin sorusu 0", "questions": 3, "people": 3, "not_found": 1}])
    async with tenant_session(sessions, acme) as s:
        rows, computed = await PgQuestionInsightRepository(s, acme).topics("ik")
        assert [r["label"] for r in rows] == ["izin sorusu 0"] and computed is not None
        every = await PgQuestionInsightRepository(s, acme).all_topics()
        assert [(r["assistant_slug"], r["label"], r["not_found"]) for r in every] == [("ik", "izin sorusu 0", 1)]
        await PgQuestionInsightRepository(s, acme).set_enabled(enabled=False, actor="test")
    async with tenant_session(sessions, acme) as s:
        assert (await s.execute(text("SELECT count(*) FROM assistant_questions"))).scalar() == 0
        assert (await s.execute(text("SELECT count(*) FROM question_topics"))).scalar() == 0


async def test_question_text_closed_to_debug_role(ro_engine):
    with pytest.raises(DBAPIError, match="permission denied"):
        async with ro_engine.connect() as conn:
            await conn.execute(text("SELECT question FROM assistant_questions"))
