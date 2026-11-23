"""conversations `FeedbackLoop`: sohbet geri bildirimi ve değerlendirme adayları (ANAYASA §9 sözleşme testi; DZ3 A1).
Gerçek `FeedbackService` iki bileşimle aynı testten geçer:
- sahte: `FakeWorld` kapsamı (`FakeConversations`, `FakeFeedback`, `FakeEvalStore`, `FakeAssistants`) +
  `FakeStorageMasker`;
- gerçek: `PgTenantScope` (Postgres + RLS; geri bildirim, konuşma, değerlendirme seti, asistan tabloları) +
  platformun `GuardrailStorageMasker`'ı (KVKK desen paketi).

Kullanıcı tarafı — portalın sohbet ekranı (👍 / 👎) ve asistanın "Geri bildirimden öneriler" sekmesi şuna dayanır:
- kişi yalnızca kendi konuşmasındaki asistan cevabına geri bildirim verir: başkasının ya da başka kurumun konuşması,
  olmayan ileti `not_found` 404; kullanıcı iletisine `validation_error` 422; kurum kullanıcısı değilse `forbidden`;
- paylaşılan geri bildirimde soru / cevap / not maskeli saklanır ve asistanın aday listesine düşer; paylaşılmayan
  ya da asistan dışı (koleksiyon) konuşmadaki geri bildirim yalnızca puan; maskeleme portu yoksa paylaşım kapanır;
- adaylar önce olumsuz, aynı puanda en yeni önce; kabul adayı (düzeltilmiş soruyla) asistanın değerlendirme setine
  `geri-bildirim` etiketiyle ekler, kapanan aday yeniden kapatılamaz (`eval_candidate_closed` 409); başka asistanın
  ya da olmayan aday `not_found`; aday uçları `conversations.feedback.review` izninde;
- geri bildirim yeniden verilince güncellenir (kabul edilmiş aday kabul edilmiş kalır; paylaşım kapatılınca aday
  düşer); geri çekilince kaydı kalmaz; paylaşma ve aday kararları denetime içeriksiz yazılır.
"""
from __future__ import annotations

from uuid import uuid4

import pytest

from hisar_core.identity import Role
from modules.conversations.contract import FeedbackLoop, Target
from modules.conversations.domain.feedback import CANDIDATE_TAG
from modules.conversations.services.feedback import FeedbackService
from modules.evaluation.contract import EvalCase
from modules.platform.adapters.guardrail_storage_masker import GuardrailStorageMasker
from tests.contracts.conversations.fakes import FakeStorageMasker
from tests.contracts.conversations.support import audit_actions, fails, made, make_side
from tests.contracts.conversations.test_storage_masker import PACK
from tests.contracts.studio.support import made as made_assistants

SOURCES = [{"n": 1, "document_id": str(uuid4()), "filename": "izin.md", "heading_path": ["Madde 2"], "page_from": 3}]


@pytest.fixture(params=["sahte", "postgres"])
def loop(request):
    side = make_side(request)
    masker = FakeStorageMasker() if side.fake else GuardrailStorageMasker(PACK)
    return side, FeedbackService(side.scope, masker)


async def test_shared_feedback_becomes_masked_candidate(loop):
    side, svc = loop
    s: FeedbackLoop = svc
    async with made(side) as m, made_assistants(side) as ma:
        owner, member = await m.person(), await m.person(role=Role.MEMBER)
        a = await ma.new()
        conv = await m.conversation(member, Target("assistant", a.id), turns=(
            ("TC kimliğim 10000000146, izin?", "ali@ornek.com adresine yaz."), ("Teşekkürler", "Rica ederim.")),
            sources=SOURCES)
        fb = await s.give(member, conv.id, 1, -1, "wrong", "  bana   ali@ornek.com yazsın ", share=True)
        assert (fb.seq, fb.rating, fb.reason, fb.note, fb.shared) == (1, -1, "wrong", "bana [EPOSTA_REDACTED] yazsın",
                                                                      True)
        mine = await s.for_conversation(member, conv.id)
        assert list(mine) == [1] and (mine[1].rating, mine[1].reason, mine[1].note, mine[1].shared) == (
            -1, "wrong", "bana [EPOSTA_REDACTED] yazsın", True) and mine[1].created_at is not None
        assert await s.for_conversation(owner, conv.id) == {}                     # başkasının geri bildirimi görünmez

        (c,) = await s.candidates(owner, a.id)
        assert (c.rating, c.reason, c.note, c.question, c.answer, c.sources, c.status) == (
            -1, "wrong", "bana [EPOSTA_REDACTED] yazsın", "TC kimliğim [TCKN_REDACTED], izin?",
            "[EPOSTA_REDACTED] adresine yaz.", SOURCES, "pending")
        assert "feedback.shared" in await audit_actions(side, side.acme)

        await s.give(member, conv.id, 3, 1, "wrong", None, share=True)                  # olumlu: neden düşer
        newer = await m.conversation(member, Target("assistant", a.id), turns=(("Rapor?", "Hazır."),))
        await s.give(member, newer.id, 1, -1, None, None, share=True)
        order = [(x.rating, x.question) for x in await s.candidates(owner, a.id)]
        assert order == [(-1, "Rapor?"), (-1, "TC kimliğim [TCKN_REDACTED], izin?"), (1, "Teşekkürler")]

        cases = await s.accept(owner, a.id, c.id, EvalCase("Yıllık izin kaç gün?", "On dört gün.", id=uuid4()))
        added = [x for x in cases if x.question == "Yıllık izin kaç gün?"]
        assert len(added) == 1 and added[0].tag == CANDIDATE_TAG and added[0].expected == "On dört gün."
        assert c.id not in [x.id for x in await s.candidates(owner, a.id)]
        await fails(s.accept(owner, a.id, c.id, EvalCase("x")), ("eval_candidate_closed", 409))
        await fails(s.dismiss(owner, a.id, c.id), ("eval_candidate_closed", 409))
        await s.give(member, conv.id, 1, -1, "incomplete", None, share=True)           # yeniden paylaşım: kabul kalır
        assert c.id not in [x.id for x in await s.candidates(owner, a.id)]

        positive = next(x for x in await s.candidates(owner, a.id) if x.rating == 1)
        await s.dismiss(owner, a.id, positive.id)
        later = await s.candidates(owner, a.id)
        assert [x.question for x in later] == ["Rapor?"]
        await s.give(member, newer.id, 1, -1, None, None, share=False)                  # paylaşım kapandı: aday düşer
        assert await s.candidates(owner, a.id) == []
        assert (await s.for_conversation(member, newer.id))[1].shared is False
        actions = await audit_actions(side, side.acme)
        assert actions.index("eval_candidate.accepted") < actions.index("eval_candidate.dismissed")

        await s.withdraw(member, conv.id, 3)
        assert list(await s.for_conversation(member, conv.id)) == [1]
        await s.withdraw(member, conv.id, 3)                                      # yoksa da sessiz


async def test_candidate_errors_and_permissions(loop):
    side, svc = loop
    async with made(side) as m, made_assistants(side) as ma:
        owner, member = await m.person(), await m.person(role=Role.MEMBER)
        a, b = await ma.new(), await ma.new()
        conv = await m.conversation(member, Target("assistant", a.id))
        await svc.give(member, conv.id, 1, -1, "other", None, share=True)
        (c,) = await svc.candidates(owner, a.id)
        case = EvalCase("Soru")
        await fails(svc.candidates(member, a.id), ("forbidden", 403))
        await fails(svc.accept(member, a.id, c.id, case), ("forbidden", 403))
        await fails(svc.dismiss(member, a.id, c.id), ("forbidden", 403))
        await fails(svc.candidates(owner, uuid4()), ("assistant_not_found", 404))
        await fails(svc.accept(owner, b.id, c.id, case), ("not_found", 404))     # başka asistanın adayı
        await fails(svc.dismiss(owner, a.id, uuid4()), ("not_found", 404))
        other = await m.person(side.globex)
        await fails(svc.candidates(other, a.id), ("assistant_not_found", 404))    # başka kurum
        assert await svc.candidates(owner, b.id) == []


async def test_give_rules(loop):
    side, svc = loop
    async with made(side) as m:
        member, someone = await m.person(role=Role.MEMBER), await m.person(role=Role.MEMBER)
        other = await m.person(side.globex)
        conv = await m.conversation(member, Target("collection", side.collection))
        for call, expected in ((svc.give(member, conv.id, 0, 1, None, None, share=False), ("validation_error", 422)),
                               (svc.give(member, conv.id, 9, 1, None, None, share=False), ("not_found", 404)),
                               (svc.give(member, uuid4(), 1, 1, None, None, share=False), ("not_found", 404)),
                               (svc.give(someone, conv.id, 1, 1, None, None, share=False), ("not_found", 404)),
                               (svc.give(other, conv.id, 1, 1, None, None, share=False), ("not_found", 404)),
                               (svc.give(member, conv.id, 1, 2, None, None, share=False), ("validation_error", 422)),
                               (svc.give(member, conv.id, 1, -1, "baska", None, share=False), ("validation_error", 422)),
                               (svc.give(side.actor(subject="kc-yok"), conv.id, 1, 1, None, None, share=False),
                                ("forbidden", 403)),
                               (svc.withdraw(someone, conv.id, 1), ("not_found", 404))):
            await fails(call, expected)
        fb = await svc.give(member, conv.id, 1, 1, None, "iyi", share=True)             # koleksiyon: aday yok
        assert (fb.shared, fb.note) == (False, "iyi")
        assert (await svc.for_conversation(member, conv.id))[1].shared is False


async def test_without_masker_sharing_is_off(loop):
    """Kullanıcı tarafı (`StorageMasker`): maskeleme portu bağlı değilse içerik saklanmaz, yalnızca puan."""
    side, _ = loop
    svc = FeedbackService(side.scope, None)
    async with made(side) as m, made_assistants(side) as ma:
        owner, member = await m.person(), await m.person(role=Role.MEMBER)
        a = await ma.new()
        conv = await m.conversation(member, Target("assistant", a.id))
        fb = await svc.give(member, conv.id, 1, -1, "wrong", "not", share=True)
        assert (fb.shared, fb.note) == (False, "not")
        assert await svc.candidates(owner, a.id) == []
