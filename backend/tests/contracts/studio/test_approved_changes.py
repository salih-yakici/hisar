"""Onaylanan studio değişiklikleri kararı kendileri yazar (CY2 K6): yayın, üretime alma, skill, yayın kuralları, kalıcı
silme. Karar değişiklikle aynı işlemdedir; istek arada sonuçlandıysa değişiklik de olmaz (`change_request_closed`)."""
from __future__ import annotations

import uuid
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any

import pytest

from hisar_core.errors import AppError
from modules.platform.contract import ChangeKind, ChangeStatus, Proposal, digest
from modules.studio.contract import SkillDraft
from modules.studio.services.archive import AssistantArchive, _fingerprint
from modules.studio.services.publishing import AssistantPublishingService
from modules.studio.services.skills import SkillsService
from tests.contracts.studio.support import made

DRAFT = SkillDraft("Aylık rapor", "Aylık rapor biçimi", "task", "Raporlama", "Üç madde yaz.", {})
KINDS = ["publish", "promote", "skill", "rules", "delete"]


@dataclass
class _Case:
    kind: ChangeKind
    fingerprint: str
    apply: Any                  # (onaylanan istek) → uygulanır
    state: Any                  # () → değişikliğin göründüğü değer


@asynccontextmanager
async def _no_rules(publishing, owner):
    """Kurumun yayın kuralı test boyunca kapalı, sonra eski değerinde (Postgres tohumunda eşik %80)."""
    before = (await publishing.publish_rules(owner))[0]
    await publishing.save_publish_rules(owner, None, require_eval=False)
    try:
        yield
    finally:
        await publishing.save_publish_rules(owner, before.min_eval_score, require_eval=before.require_eval)


@asynccontextmanager
async def _case(scope, name: str):
    owner = scope.actor()
    publishing, skills = AssistantPublishingService(scope.scope), SkillsService(scope.scope, {})
    async with made(scope) as m, _no_rules(publishing, owner):
        if name == "skill":
            slug = f"soz-{uuid.uuid4().hex[:8]}"
            s = await skills.create(owner, slug, DRAFT)

            async def version():
                return (await skills.get(owner, slug)).published_version
            try:
                yield _Case(ChangeKind.SKILL_PUBLISH, s.content.content_hash(),
                            lambda cr: skills.publish(owner, slug, "not", approved=cr), version)
            finally:
                await skills.delete(owner, slug)
            return
        if name == "rules":
            rules, flags = await publishing.publish_rules(owner)
            state = {"min_eval_score": rules.min_eval_score, "require_eval": rules.require_eval, **flags.flags()}

            async def score():
                return (await publishing.publish_rules(owner))[0].min_eval_score
            yield _Case(ChangeKind.PUBLISH_RULES, digest(state),
                        lambda cr: publishing.save_publish_rules(owner, 37, require_eval=False, approved=cr), score)
            return
        a = await m.new()

        async def assistant():
            async with scope.scope(scope.acme) as uow:
                found = await uow.assistants.get(a.id)
                return found and (found.published_version, found.test_version)
        if name == "publish":
            yield _Case(ChangeKind.ASSISTANT_PUBLISH, a.draft_fingerprint,
                        lambda cr: publishing.publish(owner, a.id, "not", approved=cr), assistant)
        elif name == "promote":
            await publishing.publish(owner, a.id, "Teste", target="test")
            yield _Case(ChangeKind.ASSISTANT_PROMOTE, "1:None",
                        lambda cr: publishing.promote(owner, a.id, approved=cr), assistant)
        else:
            archive = AssistantArchive(scope.scope)
            await archive.archive(owner, a.id)
            async with scope.scope(scope.acme) as uow:
                print_ = _fingerprint(await uow.assistants.get(a.id))
            yield _Case(ChangeKind.RESOURCE_DELETE, print_, lambda cr: archive.delete(owner, a.id, approved=cr),
                        assistant)


async def _request(scope, case: _Case):
    async with scope.scope(scope.acme) as uow:
        return (await uow.approvals.propose("kc-isteyen", Proposal(
            case.kind, f"h-{uuid.uuid4().hex[:8]}", "Hedef", {}, case.fingerprint))).request


async def _get(scope, request):
    async with scope.scope(scope.acme) as uow:
        return await uow.approvals.get(request.id)


@pytest.mark.parametrize("name", KINDS)
async def test_approved_change_writes_the_decision_itself(scope, name):
    async with _case(scope, name) as case:
        request, before = await _request(scope, case), await case.state()
        await case.apply(request)
        decided = await _get(scope, request)
        assert (decided.status, decided.decided_by) == ("approved", "kc-acme")
        assert await case.state() != before


@pytest.mark.parametrize("name", KINDS)
async def test_closed_request_changes_nothing(scope, name):
    """`approve` isteği okuduktan sonra başkası reddetti: elde bekleyen hâli var, değişiklik uygulanmaz."""
    async with _case(scope, name) as case:
        request, before = await _request(scope, case), await case.state()
        async with scope.scope(scope.acme) as uow:
            await uow.approvals.decide(request.id, ChangeStatus.REJECTED, "kc-baska", "olmaz")
        with pytest.raises(AppError) as e:
            await case.apply(request)
        assert (e.value.code, e.value.status) == ("change_request_closed", 409)
        assert await case.state() == before and (await _get(scope, request)).status == "rejected"
