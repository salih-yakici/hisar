"""conversations `QuestionSettings` (aynı işlemde soru konuları açık mı) ve `QuestionInsights` (ayar servisi)
(ANAYASA §9 sözleşme testi; DZ3 A1). Sağlayıcı tarafı: aynı testler sahte kapsama (`FakeWorld`, `FakeQuestions`) ve
gerçek kapsama (`PgTenantScope`, `PgQuestionInsightRepository`, Postgres + RLS); servis iki tarafta gerçek
`QuestionInsightsService`.

Kullanıcı tarafı — platform (kurum özeti `TenantService`), portal görünümleri (asistan içgörüleri, kullanım
desenleri) ve portalın Ayarlar ekranı şuna dayanır:
- `QuestionSettings.enabled()` kurum ayarını aynı işlemde okur; ayar hiç yazılmamışsa kapalı; kurum başına (başka
  kurumun ayarı görünmez);
- `get` ayarı, değiştireni (e-postası) ve zamanı, kurulumun saklama süresi / en az kişi eşiğiyle verir; izin
  `conversations.insights.view`, değiştirme `conversations.insights.manage` (yetkisiz `forbidden` 403);
- kapatınca yakalanan sorular hemen silinir; aç / kapa denetime içeriksiz yazılır.
"""
from __future__ import annotations

import pytest

from hisar_core.identity import Role
from modules.conversations.contract import QuestionInsights, QuestionSettings
from modules.conversations.services.question_insights import QuestionInsightsService
from tests.contracts.conversations.support import audit_actions, captured, fails, made, make_side

RETENTION, MIN_PEOPLE = 90, 5


@pytest.fixture(params=["sahte", "postgres"])
def side(request):
    return make_side(request)


async def test_settings_enabled_per_tenant(side):
    async with made(side) as m:
        m.tenants |= {side.acme, side.globex}
        async with side.scope(side.acme) as uow:
            q: QuestionSettings = uow.questions
            assert await q.enabled() is False                                  # satır yok: kapalı
            assert await uow.questions.setting() == (False, None, None, None)
            await uow.questions.set_enabled(enabled=True, actor="sahip@acme.test")
            assert await q.enabled() is True                                   # aynı işlemde görünür
        async with side.scope(side.globex) as uow:
            assert await uow.questions.enabled() is False                      # başka kurum etkilenmez
        async with side.scope(side.acme) as uow:
            enabled, salt, by, at = await uow.questions.setting()
            assert (enabled, by) == (True, "sahip@acme.test") and salt and at is not None


async def test_service_get_set_permissions_and_purge(side):
    async with made(side) as m:
        m.tenants.add(side.acme)
        owner = await m.person()
        svc: QuestionInsights = QuestionInsightsService(side.scope, RETENTION, MIN_PEOPLE)
        before = await svc.get(owner)
        assert (before.enabled, before.changed_by, before.changed_at, before.retention_days, before.min_people) == (
            False, None, None, RETENTION, MIN_PEOPLE)

        on = await svc.set(owner, enabled=True)
        assert (on.enabled, on.changed_by) == (True, f"{owner.subject}@soz.test") and on.changed_at is not None
        async with side.scope(side.acme) as uow:
            first_salt = (await uow.questions.setting())[1]
            await uow.questions.capture("ik", "a" * 64, "Yıllık izin kaç gün?", not_found=False)
            await uow.questions.capture("ik", "b" * 64, "Rapor nerede?", not_found=True)
        assert await captured(side, side.acme) == [("ik", "Rapor nerede?", True), ("ik", "Yıllık izin kaç gün?", False)]
        assert (await svc.set(owner, enabled=True)).enabled is True                    # açıkken yeniden açmak tuzu değiştirmez
        async with side.scope(side.acme) as uow:
            assert (await uow.questions.setting())[1] == first_salt

        off = await svc.set(owner, enabled=False)
        assert off.enabled is False and await captured(side, side.acme) == []   # kapatınca sorular silinir
        assert (await svc.get(owner)).changed_by == f"{owner.subject}@soz.test"
        actions = await audit_actions(side, side.acme)
        assert actions[-3:] == ["question_insights.enabled", "question_insights.enabled", "question_insights.disabled"]
        async with side.scope(side.acme) as uow:
            await uow.questions.set_enabled(enabled=True, actor="x")
            assert (await uow.questions.setting())[1] != first_salt              # yeniden açınca yeni tuz

        member = await m.person(role=Role.MEMBER)
        await fails(svc.get(member), ("forbidden", 403))
        admin = await m.person(role=Role.ADMIN)
        assert (await svc.get(admin)).enabled is True                          # görme izni yöneticide
        await fails(svc.set(admin, enabled=False), ("forbidden", 403))                 # değiştirme yalnızca sahipte
        await fails(svc.set(member, enabled=False), ("forbidden", 403))


async def test_unknown_person_is_named_by_subject(side):
    """Kurumda kullanıcı kaydı olmayan kişi (ör. henüz uzlaştırılmamış) ayarı değiştirirse değiştiren kimliğidir."""
    async with made(side) as m:
        m.tenants.add(side.acme)
        svc = QuestionInsightsService(side.scope, RETENTION, MIN_PEOPLE)
        ghost = side.actor(subject="kc-kayitsiz")
        assert (await svc.set(ghost, enabled=True)).changed_by == "kc-kayitsiz"
