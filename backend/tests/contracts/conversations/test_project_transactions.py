"""conversations: paylaşılan projede işlem bütünlüğü (PPY, ADR-110 Ek 1; security §5 şart 2.4, 2.12, 2.13). Gerçek
servisler sahte (`FakeWorld`) ve gerçek (`PgTenantScope`; Postgres + RLS) bileşimle.

- Aynı işlemdeki grup paylaşımı silme ve prompt ekleme, hatada birlikte geri döner (iki tarafta da).
- Proje silinince başkasının sohbeti resim ekiyle kalır; yalnızca sahibin resmi depodan silinir.
- Yarışlar yalnızca Postgres'te, gerçekten açık iki bağlantıyla: `_waiting` ikinci işlemin kilitte beklediğini
  `pg_locks`'tan görmeden ilki bırakılmaz (süreye yaslanmaz). İki eşzamanlı `PUT /shares`'ten biri 409; proje silme ile
  yeni sohbet hangi sırada olursa olsun sahibin sohbeti projesiz artakalmaz, başkasınınki projesiz kalır. Cevabı
  kaydeden servis süren silmeyi bekler: sahibi 404 alır, başkasının cevabı projesiz kaydedilir.
"""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError

from hisar_core.errors import AppError
from modules.conversations.contract import GENERAL, ChatAnswer, ProjectShare, ProjectShareList, ShareLevel, image_key
from modules.conversations.services.project_prompts import ProjectPromptService
from modules.conversations.services.project_shares import ProjectShareService
from modules.conversations.services.projects import ProjectService
from tests.contracts.conversations.fakes import (
    FakeAssistantGateway,
    FakeGuardChecks,
    FakeImageStore,
    FakeStorageMasker,
)
from tests.contracts.conversations.support import made, make_side, set_team, sql, user_id
from tests.contracts.conversations.test_conversations import _service
from tests.contracts.conversations.test_general_chat import general
from tests.contracts.platform.fakes import FakeApiKeyGateway, FakeRateLimiter

VIEW = ShareLevel.VIEW


@pytest.fixture(params=["sahte", "postgres"])
def side(request):
    return make_side(request)


@pytest.fixture(params=["postgres"])
def real(request):
    return make_side(request)


def _shares(side) -> ProjectShareService:
    return ProjectShareService(side.scope, FakeRateLimiter())


async def _waiting(side, count: int) -> None:
    """`count` işlem kilitte bekleyene dek (en çok 10 sn)."""
    for _ in range(500):
        if (await sql(side, side.acme, "SELECT count(*) AS n FROM pg_locks WHERE NOT granted"))[0].n >= count:
            return
        await asyncio.sleep(0.02)
    pytest.fail(f"{count} işlem kilitte beklemedi")


async def _chat(side, who, project_id, image: str | None = None):
    """Projede sohbet (depoyla), istenirse resim ekli: (sohbet, resim anahtarı)."""
    async with side.scope(who.tenant_id) as uow:
        uid = await user_id(uow, who)
        chat = await uow.conversations.create(uid, GENERAL, "Sohbet", project_id=project_id)
        if image is None:
            return chat.id, None
        attachment = uuid4()
        key = image_key(who.tenant_id, who.subject, attachment)
        await uow.attachments.create_image(uid, attachment, image, key)
        await uow.attachments.link([attachment], chat.id, 0)
        return chat.id, key


async def test_failed_transaction_restores_shares_prompts_and_version(side):
    projects, prompts, shares = ProjectService(side.scope, FakeGuardChecks()), ProjectPromptService(side.scope), \
        _shares(side)
    async with made(side) as m:
        group = f"{uuid4().hex[:8]}/ik"
        owner = await m.person()
        await m.person(groups=(group,))
        project = await projects.create(owner, "Bütçe")
        kept = await prompts.create(owner, project.id, "Kalan", "Metin")
        listed = await shares.replace(owner, project.id, project.version, [ProjectShare(VIEW, group_path=group)])
        with pytest.raises(RuntimeError, match="yarıda"):
            async with side.scope(side.acme) as uow:
                [refs] = [r for r in uow.group_references if r.kind == "project"]
                assert await refs.remove(group) == 1
                await uow.project_prompts.create(project.id, "Yeni", "Metin")
                assert (await uow.project_shares.for_projects([project.id])) == {}         # aynı işlemde görünür
                assert await uow.project_prompts.count(project.id) == 2
                raise RuntimeError("yarıda")
        assert await shares.list(owner, project.id) == listed                              # satır ve sürüm geri döndü
        assert [p.id for p in await prompts.list(owner, project.id)] == [kept.id]


async def test_others_image_survives_project_deletion(side):
    images = FakeImageStore()
    projects = ProjectService(side.scope, FakeGuardChecks(), images)
    async with made(side) as m:
        owner, friend = await m.person(), await m.person()
        project = await projects.create(owner, "Bütçe")
        await _shares(side).replace(owner, project.id, project.version, [ProjectShare(VIEW, await _uid(side, friend))])
        (_, mine), (chat, theirs) = [await _chat(side, who, project.id, "resim.png") for who in (owner, friend)]
        for key in (mine, theirs):
            await images.put(key, b"webp")
        assert await projects.delete(owner, project.id) == 1
        assert set(images.objects_by_key) == {theirs}
        async with side.scope(side.acme) as uow:
            kept = await uow.conversations.get(await user_id(uow, friend), chat)
            assert kept is not None and kept.project_id is None
            assert [a.image_key for a in await uow.attachments.for_conversation(chat)] == [theirs]


async def _uid(side, who):
    async with side.scope(who.tenant_id) as uow:
        return await user_id(uow, who)


async def test_two_parallel_share_writes_one_conflicts(real):
    shares = _shares(real)
    async with made(real) as m:
        owner, first, second = await m.person(), await m.person(), await m.person()
        project = await ProjectService(real.scope, FakeGuardChecks()).create(owner, "Bütçe")
        lists = [[ProjectShare(VIEW, await _uid(real, who))] for who in (first, second)]
        async with real.scope(real.acme) as uow:                      # ikisi de kilitte buluşur
            await uow.projects.lock(project.id)
            writes = [asyncio.create_task(shares.replace(owner, project.id, project.version, rows)) for rows in lists]
            await _waiting(real, 2)
        results = await asyncio.gather(*writes, return_exceptions=True)
        [saved] = [r for r in results if isinstance(r, ProjectShareList)]
        [refused] = [r for r in results if isinstance(r, AppError)]
        assert (refused.code, refused.status) == ("project_conflict", 409)
        assert await shares.list(owner, project.id) == saved and list(saved.shares) in lists     # listeler karışmadı
        assert saved.version == project.version + 1


async def test_chat_opened_first_is_deleted_with_the_project(real):
    """Yeni sohbet commit edilmeden silme başlar: silme bekler, sonra sahibin sohbetini siler, başkasınınkini bırakır."""
    projects = ProjectService(real.scope, FakeGuardChecks())
    async with made(real) as m:
        owner, friend = await m.person(), await m.person()
        for who, deleted in ((owner, 1), (friend, 0)):
            project = await projects.create(owner, "Bütçe")
            async with real.scope(real.acme) as uow:
                uid = await user_id(uow, who)
                chat = await uow.conversations.create(uid, GENERAL, "Sohbet", project_id=project.id)
                deletion = asyncio.create_task(projects.delete(owner, project.id))
                await _waiting(real, 1)
            assert await deletion == deleted
            rows = await sql(real, real.acme, "SELECT project_id FROM conversations WHERE tenant_id = :t AND id = :c",
                             c=chat.id)
            assert [r.project_id for r in rows] == ([] if who is owner else [None])


def _paused(side):
    """→ (kapsam, işlem bitti, commit et): kapsam `commit et` gelene dek commit etmez."""
    done, commit = asyncio.Event(), asyncio.Event()

    @asynccontextmanager
    async def scope(tenant):
        async with side.scope(tenant) as uow:
            yield uow
            done.set()
            await asyncio.wait_for(commit.wait(), 15)
    return scope, done, commit


async def test_answer_saved_during_deletion(real):
    """Silme commit edilmeden cevap biter: kayıt proje kilidinde bekler (`FOR KEY SHARE`). Silme bitince sahibi 404
    `project_not_found` alır, sohbeti yazılmaz; başkasının cevabı projesiz sohbete yazılır."""
    paused, deleted, commit = _paused(real)
    chats = _service(real, FakeAssistantGateway(FakeApiKeyGateway()), FakeStorageMasker())
    before = await set_team(real, "team-acme")
    try:
        async with made(real) as m, general(real):
            owner, friend = await m.person(), await m.person()
            project = await ProjectService(real.scope, FakeGuardChecks()).create(owner, "Bütçe", "Kısa yaz.")
            await _shares(real).replace(owner, project.id, project.version,
                                        [ProjectShare(VIEW, await _uid(real, friend))])
            started = [await chats.stream(who, GENERAL, None, "Selam", project_id=project.id)
                       for who in (owner, friend)]
            for events in started:
                await anext(events)
            deletion = asyncio.create_task(ProjectService(paused, FakeGuardChecks()).delete(owner, project.id))
            await asyncio.wait_for(deleted.wait(), 10)

            async def last(events):
                return [e async for e in events][-1]
            saves = [asyncio.create_task(last(events)) for events in started]
            await _waiting(real, 2)
            commit.set()
            assert await deletion == 0
            refused, answer = await asyncio.gather(*saves, return_exceptions=True)
            assert isinstance(refused, AppError) and (refused.code, refused.status) == ("project_not_found", 404)
            assert isinstance(answer, ChatAnswer)
            assert await chats.list(owner, None) == []
            [kept] = await chats.list(friend, None)
            assert (kept.id, kept.project_id, kept.project_lost) == (answer.conversation_id, None, False)
    finally:
        await set_team(real, before)


async def test_chat_opened_during_deletion_is_refused(real):
    """Silme commit edilmeden sohbet açılır (depoyla): ekleme bekler, silme bitince reddedilir; projesiz sohbet
    kalmaz."""
    paused, deleted, commit = _paused(real)
    async with made(real) as m:
        owner, friend = await m.person(), await m.person()
        project = await ProjectService(real.scope, FakeGuardChecks()).create(owner, "Bütçe")
        deletion = asyncio.create_task(ProjectService(paused, FakeGuardChecks()).delete(owner, project.id))
        await asyncio.wait_for(deleted.wait(), 10)
        chats = [asyncio.create_task(_chat(real, who, project.id)) for who in (owner, friend)]
        await _waiting(real, 2)
        commit.set()
        assert await deletion == 0
        for result in await asyncio.gather(*chats, return_exceptions=True):
            assert isinstance(result, IntegrityError)
        users = [await _uid(real, who) for who in (owner, friend)]
        assert await sql(real, real.acme, "SELECT 1 FROM conversations WHERE tenant_id = :t AND user_id = ANY(:u)",
                         u=users) == []
