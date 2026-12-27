"""conversations `ProjectPrompts`: projenin hazır prompt'ları (PPY, ADR-110 Ek 1; ANAYASA §9 sözleşme testi, sağlayıcı
tarafı). Gerçek `ProjectPromptService` iki bileşimle aynı testten geçer:
- sahte: `FakeWorld` kapsamı (`FakeProjects`, `FakeProjectPrompts`);
- gerçek: `PgTenantScope` (Postgres + RLS; `project_prompts`, göç 0130).

Kullanıcı tarafı — portalın proje sayfası ve yazma kutusunun "+" menüsü şuna dayanır:
- prompt ad + metinle eklenir, değişir, silinir; liste eklenme sırasıyla;
- projeyi yalnızca sahibi görür: kurum yöneticisi dahil başkası, başka kurum, olmayan proje `project_not_found` 404;
  başka projenin prompt'u `project_prompt_not_found` 404 (security §5 şart 1.6);
- sayı `project_prompts_max`'la sınırlı (409; 0 → eklenemez, var olanlar kalır), eşzamanlı eklemede de; metin
  `chat_message_max_chars`'ı aşamaz (422), değişmeyen metin düşen sınıra takılmaz;
- `projects_per_user = 0` → her işlem 403 `projects_disabled` (şart 1.8);
- proje silinince prompt'ları gider; denetim kaydında ve logda ad, metin yok (şart 1.7).
"""
from __future__ import annotations

import asyncio
import json
import logging
from uuid import uuid4

import pytest

from hisar_core.errors import AppError
from hisar_core.identity import Role
from hisar_core.limits import Limit
from modules.conversations.contract import ProjectPrompts
from modules.conversations.services.project_prompts import ProjectPromptService
from modules.conversations.services.projects import ProjectService
from tests.contracts.conversations.fakes import FakeGuardChecks
from tests.contracts.conversations.support import fails, made, make_side, sql

NAME, BODY = "Haftalık özet", "Bu haftanın toplantı notlarını\nüç maddede özetle."
MISSING, GONE = ("project_not_found", 404), ("project_prompt_not_found", 404)


@pytest.fixture(params=["sahte", "postgres"])
def side(request):
    return make_side(request)


def _services(side) -> tuple[ProjectService, ProjectPrompts]:
    return ProjectService(side.scope, FakeGuardChecks()), ProjectPromptService(side.scope)


async def _set(side, limit: Limit, value: int | None) -> None:
    """Kurum değeri; None → varsayılana döner."""
    async with side.scope(side.acme) as uow:
        if value is not None:
            await uow.limits.change(side.acme, limit, value, "kc-ops", "sözleşme testi")
        elif limit in await uow.limits.overrides(side.acme):
            await uow.limits.reset(side.acme, limit, "kc-ops", "sözleşme testi")


async def _audit(side) -> list[tuple[str, dict]]:
    if side.fake:
        return [(a, d) for t, a, _, d in side.world.audit if t == side.acme and a.startswith("project.prompt_")]
    rows = await sql(side, side.acme, "SELECT action, detail FROM audit_log WHERE tenant_id = :t "
                                      "AND action LIKE 'project.prompt_%' ORDER BY id")
    return [(r.action, r.detail if isinstance(r.detail, dict) else json.loads(r.detail)) for r in rows]


async def test_lifecycle_and_audit_without_content(side, caplog):
    projects, svc = _services(side)
    caplog.set_level(logging.DEBUG, logger="hisar")
    async with made(side) as m:
        owner = await m.person(role=Role.MEMBER)
        project = await projects.create(owner, "Bütçe")
        first = await svc.create(owner, project.id, f"  {NAME} ", f"\n{BODY}  ")
        assert (first.name, first.body) == (NAME, BODY)
        second = await svc.create(owner, project.id, "İkinci", "Kısa yaz")
        assert await svc.list(owner, project.id) == [first, second]
        renamed = await svc.update(owner, project.id, first.id, name="Aylık özet")
        assert (renamed.name, renamed.body, renamed.created_at) == ("Aylık özet", BODY, first.created_at)
        assert (await svc.update(owner, project.id, first.id, body="Yeni metin")).name == "Aylık özet"
        assert [p.name for p in await svc.list(owner, project.id)] == ["Aylık özet", "İkinci"]     # sıra değişmez
        await svc.delete(owner, project.id, first.id)
        assert await svc.list(owner, project.id) == [second]
        for call in (svc.delete(owner, project.id, first.id), svc.update(owner, project.id, first.id, name="x")):
            await fails(call, GONE)
        audit = (await _audit(side))[-5:]
        assert [a.rsplit("_", 1)[1] for a, _ in audit] == ["created", "created", "updated", "updated", "deleted"]
        assert audit[0][1] == {"by": owner.subject, "project_id": str(project.id), "body_chars": len(BODY)}
        assert audit[-1][1] == {"by": owner.subject, "project_id": str(project.id)}
        for secret in (NAME, "Aylık özet", "toplantı notlarını", "Yeni metin"):
            assert secret not in repr(audit) and secret not in caplog.text


async def test_only_the_project_owner_and_only_its_own_prompts(side):
    projects, svc = _services(side)
    async with made(side) as m:
        owner, admin = await m.person(role=Role.MEMBER), await m.person(role=Role.ADMIN)
        colleague, stranger = await m.person(role=Role.MEMBER), await m.person(side.globex)
        mine, other = await projects.create(owner, "Bir"), await projects.create(owner, "İki")
        prompt = await svc.create(owner, mine.id, NAME, BODY)

        async def rejected(who, project_id, expected, *, listing=True):
            if listing:
                await fails(svc.list(who, project_id), expected)
                await fails(svc.create(who, project_id, "x", "x"), expected)
            await fails(svc.update(who, project_id, prompt.id, name="x"), expected)
            await fails(svc.delete(who, project_id, prompt.id), expected)
        for who in (admin, colleague, stranger):
            await rejected(who, mine.id, MISSING)
        await rejected(owner, uuid4(), MISSING)
        await rejected(owner, other.id, GONE, listing=False)                     # başka projenin kimliğiyle
        assert await svc.list(owner, other.id) == [] and await svc.list(owner, mine.id) == [prompt]
        await projects.delete(owner, mine.id)                                    # prompt'ları projeyle gider
        await fails(svc.list(owner, mine.id), MISSING)
        if not side.fake:
            assert await sql(side, side.acme, "SELECT 1 FROM project_prompts WHERE id = :i", i=prompt.id) == []


async def test_limits_validation_and_disabled(side):
    projects, svc = _services(side)
    invalid = ("validation_error", 422)
    async with made(side) as m:
        owner = await m.person()
        project = await projects.create(owner, "Bütçe")
        for name, body in ((" ", BODY), ("x" * 81, BODY), (NAME, " \n")):
            await fails(svc.create(owner, project.id, name, body), invalid)
        try:
            await _set(side, Limit.PROJECT_PROMPTS_MAX, 1)
            long = await svc.create(owner, project.id, NAME, "x" * 1500)
            await fails(svc.create(owner, project.id, "İkinci", BODY), ("project_prompt_limit_reached", 409))
            await _set(side, Limit.CHAT_MESSAGE_MAX_CHARS, 1000)                 # düşen sınır: eski metin kalır
            assert (await svc.update(owner, project.id, long.id, name="Ad", body="x" * 1500)).name == "Ad"
            await fails(svc.update(owner, project.id, long.id, body="y" * 1001), invalid)
            await _set(side, Limit.PROJECT_PROMPTS_MAX, 0)                       # eklenemez; var olan durur
            await fails(svc.create(owner, project.id, "İkinci", BODY), ("project_prompt_limit_reached", 409))
            assert [p.id for p in await svc.list(owner, project.id)] == [long.id]
            await _set(side, Limit.PROJECTS_PER_USER, 0)
            for call in (svc.list(owner, project.id), svc.create(owner, project.id, "x", "x"),
                         svc.update(owner, project.id, long.id, name="x"), svc.delete(owner, project.id, long.id)):
                await fails(call, ("projects_disabled", 403))
        finally:
            for limit in (Limit.PROJECTS_PER_USER, Limit.PROJECT_PROMPTS_MAX, Limit.CHAT_MESSAGE_MAX_CHARS):
                await _set(side, limit, None)


async def test_concurrent_creates_respect_the_limit(side):
    """Denetmen notu 9: eşzamanlı eklemeler proje satırı kilidiyle sıralanır; sayı kısıtı aşılmaz."""
    projects, svc = _services(side)
    async with made(side) as m:
        owner = await m.person()
        project = await projects.create(owner, "Bütçe")
        await _set(side, Limit.PROJECT_PROMPTS_MAX, 2)
        try:
            results = await asyncio.gather(*(svc.create(owner, project.id, f"P{i}", BODY) for i in range(5)),
                                           return_exceptions=True)
            errors = [r for r in results if isinstance(r, BaseException)]
            assert all(isinstance(e, AppError) and e.code == "project_prompt_limit_reached" for e in errors), errors
            assert len(errors) == 3 and len(await svc.list(owner, project.id)) == 2
        finally:
            await _set(side, Limit.PROJECT_PROMPTS_MAX, None)
