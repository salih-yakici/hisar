"""studio sözleşmesi: bağımlılık uyarıları `AssistantDependencies` (ADR-049; ANAYASA §9 sözleşme testi; DZ3 A1).
Gerçek servis (`DependenciesService`) sahte kapsamla (portal testlerinin dünyası) ve Postgres kapsamıyla aynı
testten geçer; bağlantı (connections), değerlendirme (evaluation) ve ses (voice) okumaları kapsamın sağladığı
sözleşmelerden.

Kullanıcı tarafı — portal (asistan uyarı paneli, kurum özeti, silme / geri çekme öncesi etki) şuna dayanır:
- asistanın sorunları taslak ve çalışan sürümler (üretim / test; aynı sürüm bir kez) için ayrı hedefle: silinmiş
  bağlantı, kaldırılmış skill (taslakta uyarı, sürümde bilgi), silinmiş ya da yayında olmayan alt asistan;
- kurum özeti yalnızca sorunu olan asistanlar;
- etki: taslağı ya da çalışan sürümü bağlantıyı / skill'i kullanan asistanlar; ikisi de yoksa 422;
- panel `görür` (üyeye 403), özet ve etki `studio.assistants.manage` (403); başka kurumun asistanı 404.
"""
from uuid import uuid4

import pytest

from hisar_core.errors import AppError
from hisar_core.identity import Role
from modules.studio.contract import AssistantDependencies, Definition
from modules.studio.contract.definition import Delegate
from modules.studio.services.dependencies import DependenciesService
from tests.contracts.studio.support import made


def _code(e: pytest.ExceptionInfo) -> tuple[str, int]:
    return e.value.code, e.value.status


async def test_issues_summary_and_impact(scope):
    svc: AssistantDependencies = DependenciesService(scope.scope, {})
    owner, member, other = scope.actor(), scope.actor(role=Role.MEMBER, subject="kc-uye"), scope.actor(scope.globex)
    tag = uuid4().hex[:6]
    conn, skill, gone = f"bag-{tag}", f"skill-{tag}", f"silinmis-{tag}"
    async with made(scope) as m:
        quiet = await m.new()
        broken = await m.new(definition=Definition("strong", "Sorunlu", (), skills=(skill,), mcp=(conn,),
                                                   delegates=(Delegate(gone, "her"), Delegate(quiet.slug, "bazen"))),
                             publish=True)
        issues = {(i.kind, i.target, i.subject, i.severity, i.version) for i in await svc.for_assistant(owner, broken.id)}
        assert issues == {
            ("connection_missing", "draft", conn, "warning", None), ("skill_missing", "draft", skill, "warning", None),
            ("delegate_missing", "draft", gone, "warning", None),
            ("delegate_unpublished", "draft", quiet.slug, "warning", None),
            ("connection_missing", "production", conn, "warning", 1), ("skill_missing", "production", skill, "info", 1),
            ("delegate_missing", "production", gone, "warning", 1),
            ("delegate_unpublished", "production", quiet.slug, "warning", 1)}       # test = üretim: bir kez
        assert await svc.for_assistant(owner, quiet.id) == []
        summary = {x.assistant.id: x for x in await svc.summary(owner)}
        assert broken.id in summary and quiet.id not in summary
        assert summary[broken.id].warnings == 7

        old = await m.new(definition=Definition("strong", "Eski", (), skills=(skill,)), publish=True)
        async with scope.scope(scope.acme) as uow:                         # taslak bırakır, yayındaki kullanır
            await uow.assistants.update(old.id, old.name, None, Definition("strong", "Yeni", ()))
        assert {a.id for a in await svc.impact(owner, connection=conn)} == {broken.id}
        assert {a.id for a in await svc.impact(owner, skill=skill)} == {broken.id, old.id}
        assert await svc.impact(owner, connection=f"yok-{tag}") == []

        for call, code in ((svc.impact(owner), ("validation_error", 422)),
                           (svc.summary(member), ("forbidden", 403)),
                           (svc.impact(member, skill=skill), ("forbidden", 403)),
                           (svc.for_assistant(member, broken.id), ("forbidden", 403)),
                           (svc.for_assistant(other, broken.id), ("assistant_not_found", 404))):
            with pytest.raises(AppError) as e:
                await call
            assert _code(e) == code
        assert broken.id not in {x.assistant.id for x in await svc.summary(other)}
