"""conversations kiracı işlemindeki depoların okuma yöntemleri (ANAYASA §9; DZ3 A1): portal görünümlerinin okuduğu
geri bildirim sayımları ve tutarlılık göstergesi. Aynı testler sahte kapsama (`FakeFeedback`, `FakeConversations`) ve
gerçek kapsama (`PgTenantScope`: `PgFeedbackRepository`, `PgConversationRepository`; Postgres + RLS).

Kullanıcı tarafı — portal görünümleri (asistan sağlığı, asistan içgörüleri, değer raporu, tutarlılık) şuna dayanır:
- `counts_by_slug` asistan kısa adına (👍, 👎) verir: kurum asistanı verilen eşlemeden, koleksiyon sohbeti doküman
  asistanına, gerisi (genel sohbet ve eşlemede olmayan asistan) genel asistana; zaman aralığı yarı açık;
- `satisfaction` kurum asistanının sayıları ve bekleyen aday sayısı; `satisfaction_by_slug` yerleşik asistanın
  (doküman / genel) sayıları; `ratings_daily` günlük sayılar (kurum asistanı kimliğiyle, yerleşikte kısa adla; kurum
  asistanının kısa adı kimliksiz bir şey saymaz; gün kurumun diliminde, BK D3); olumsuzda nedenler sayılır; `pending_candidates` kurumun tamamı;
- `target_ids` konuşma ve geri bildirimlerin işaret ettiği (asistan, koleksiyon) kimlikleri; hepsi kurum başına.
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from hisar_core.identity import Role
from modules.conversations.contract import GENERAL, FeedbackInput, Satisfaction, Target
from tests.contracts.conversations.support import made, make_side, user_id
from tests.contracts.studio.support import made as made_assistants


@pytest.fixture(params=["sahte", "postgres"])
def side(request):
    return make_side(request)


async def _rate(side, actor, conversation, seq, rating, reason=None, share=False):
    async with side.scope(actor.tenant_id) as uow:
        await uow.feedback.upsert(await user_id(uow, actor), conversation.id, seq, conversation.target,
                                  FeedbackInput(rating, reason, None, share), "Soru" if share else None,
                                  "Cevap" if share else None, [])


def _day(tz: str):
    """Geri bildirimin (az önce yazıldı) kurumun dilimindeki günü; beklenen gün testte zoneinfo ile hesaplanır."""
    return datetime.now(UTC).astimezone(ZoneInfo(tz)).date()


async def test_feedback_counts(side):
    two = (("Bir", "Bir cevap"), ("İki", "İki cevap"))
    async with made(side) as m, made_assistants(side) as ma:
        member, other = await m.person(role=Role.MEMBER), await m.person(side.globex)
        a, b = await ma.new(), await ma.new()
        on_a = await m.conversation(member, Target("assistant", a.id), two)
        on_b = await m.conversation(member, Target("assistant", b.id))
        on_col = await m.conversation(member, Target("collection", side.collection), two)
        general = await m.conversation(member, GENERAL)
        await _rate(side, member, on_a, 1, -1, "wrong", share=True)
        await _rate(side, member, on_a, 3, 1, share=True)
        await _rate(side, member, on_b, 1, -1, "incomplete")
        await _rate(side, member, on_col, 1, -1, "bad_source")
        await _rate(side, member, on_col, 3, 1)
        await _rate(side, member, general, 1, 1)
        theirs = await m.conversation(other, GENERAL)
        await _rate(side, other, theirs, 1, -1, "other", share=False)

        start, end = datetime.now(UTC) - timedelta(days=1), datetime.now(UTC) + timedelta(days=1)
        utc = "UTC"
        async with side.scope(side.acme) as uow:
            f = uow.feedback
            assert await f.counts_by_slug(start, end, {a.id: a.slug}) == {
                a.slug: (1, 1), "document-assistant": (1, 1), "general-assistant": (1, 1)}   # b eşlemede yok
            assert await f.counts_by_slug(end, end + timedelta(days=1), {a.id: a.slug}) == {}
            assert await f.satisfaction(a.id, start, end) == Satisfaction(1, 1, {"wrong": 1}, 2)
            assert await f.satisfaction(b.id, start, end) == Satisfaction(0, 1, {"incomplete": 1}, 0)
            assert await f.satisfaction_by_slug("document-assistant", start, end) == Satisfaction(
                1, 1, {"bad_source": 1}, 0)
            assert await f.satisfaction_by_slug("general-assistant", start, end) == Satisfaction(1, 0, {}, 0)
            assert await f.satisfaction_by_slug(a.slug, start, end) == Satisfaction(0, 0, {}, 0)
            assert await f.ratings_daily(a.slug, start, end, a.id, timezone=utc) == [(_day(utc), 1, 1)]
            assert await f.ratings_daily("document-assistant", start, end, timezone=utc) == [(_day(utc), 1, 1)]
            assert await f.ratings_daily(a.slug, start, end, timezone=utc) == []       # kimliksiz kurum asistanı
            # Gün kurumun diliminde: UTC+14 ve UTC−11'den en az birinin günü her an UTC gününden farklıdır
            for tz in ("Pacific/Kiritimati", "Pacific/Pago_Pago"):
                assert await f.ratings_daily(a.slug, start, end, a.id, timezone=tz) == [(_day(tz), 1, 1)]
            assert await f.pending_candidates() == 2

            assistants, collections = await uow.feedback.target_ids()
            assert (assistants, collections) == ({a.id, b.id}, {side.collection})
            assistants, collections = await uow.conversations.target_ids()
            assert (assistants, collections) == ({a.id, b.id}, {side.collection})
        async with side.scope(side.globex) as uow:
            assert await uow.feedback.pending_candidates() == 0
            assert await uow.feedback.counts_by_slug(start, end, {}) == {"general-assistant": (0, 1)}
            assert await uow.conversations.target_ids() == (set(), set())
