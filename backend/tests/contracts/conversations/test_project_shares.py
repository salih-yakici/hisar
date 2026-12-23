"""conversations `ProjectShares` ve paylaşılan projede `Projects`, `ProjectPrompts`, sohbet süzgeci (PPY, ADR-110 Ek 1;
ANAYASA §9 sözleşme testi, sağlayıcı tarafı). Gerçek servisler sahte (`FakeWorld`) ve gerçek (`PgTenantScope`; Postgres +
RLS, `project_shares`, göç 0131) bileşimle aynı testten geçer.

Kullanıcı tarafı — portalın paylaşım penceresi, üç sekmesi ve üç yetkili proje sayfası şuna dayanır (security §5 şart
2.1–2.14, §8):
- görüntüleyen okur; düzenleyen talimatı ve prompt'ları yazar; paylaşımı değiştirmek ve silmek yalnızca sahibin. Görüp
  yetkisi yetmeyen 403 `forbidden`; erişimi olmayan (kurum yöneticisi dahil), başka kurum ve olmayan aynı 404;
- üst gruba verilen yetki alt gruba iner, en geniş yetki geçerli;
- bütün kuruma açmak `share_org` ister, kapatmak istemez; açıkken izinsiz sahip öteki paylaşımları değiştirir;
- her yazma sürüm koşullu (409 `project_conflict`); denetim beklenirken yetkisi kalkan yazamaz, araya giren değişiklik
  ezilmez, ayrılan kişi eski listeyle geri eklenmez;
- `project_shares_max = 0`: paylaşım uçları proje aranmadan 403 `project_sharing_disabled`, paylaşımla gelen 404;
  satırlar silinmez, açılınca geri gelir;
- başka kurumun gerçek kişisi, olmayan kişiyle aynı 422;
- proje silinince yalnızca sahibin sohbetleri gider; grup silinince paylaşımı gider, aynı adlı yeni grup devralmaz;
- sohbet sayısı ve süzgeci yalnızca kişinin kendi sohbetleri;
- denetim kaydında ve logda e-posta, proje adı, talimat, prompt metni ve arama metni yok.
"""
from __future__ import annotations

import json
import logging
from contextlib import asynccontextmanager
from types import SimpleNamespace
from uuid import uuid4

import pytest

from hisar_core.errors import AppError
from hisar_core.identity import Role
from hisar_core.limits import Limit
from hisar_core.resource_access import effective_groups
from modules.conversations.contract import (
    GENERAL,
    ProjectAccess,
    ProjectShare,
    ProjectShares,
    ProjectSharing,
    SharedScope,
    ShareLevel,
)
from modules.conversations.services.conversations import ConversationService
from modules.conversations.services.project_prompts import ProjectPromptService
from modules.conversations.services.project_shares import ProjectShareService
from modules.conversations.services.projects import ProjectService
from tests.contracts.conversations.fakes import FakeGuardChecks
from tests.contracts.conversations.support import fails, made, make_side, sql, user_id
from tests.contracts.platform.fakes import FakeRateLimiter

VIEW, EDIT = ShareLevel.VIEW, ShareLevel.EDIT
EVERYONE = ProjectShare(VIEW)
MISSING, FORBIDDEN = ("project_not_found", 404), ("forbidden", 403)
CONFLICT, DISABLED = ("project_conflict", 409), ("project_sharing_disabled", 403)
INVALID = ("validation_error", 422)


@pytest.fixture(params=["sahte", "postgres"])
def app(request):
    """Dört servis aynı kapsamda; `guard` ve hız sınırlayıcı sahte."""
    side, guard = make_side(request), FakeGuardChecks()
    shares: ProjectShares = ProjectShareService(side.scope, FakeRateLimiter())
    return SimpleNamespace(side=side, guard=guard, shares=shares, projects=ProjectService(side.scope, guard),
                           prompts=ProjectPromptService(side.scope),
                           chats=ConversationService(side.scope, None))  # type: ignore[arg-type]  (yalnızca liste)


async def _uid(app, who):
    async with app.side.scope(who.tenant_id) as uow:
        return await user_id(uow, who)


async def _share(app, owner, project_id, *shares: ProjectShare):
    current = await app.projects.get(owner, project_id)
    return await app.shares.replace(owner, project_id, current.version, list(shares))


async def _chat(app, who, project_id):
    """Kişinin projedeki sohbeti, iletisi ve ekiyle (depoyla; paylaşılan projede sohbet ucu adım 9'da)."""
    async with app.side.scope(who.tenant_id) as uow:
        uid = await user_id(uow, who)
        chat = await uow.conversations.create(uid, GENERAL, "Sohbet", project_id=project_id)
        attachment = await uow.attachments.create(uid, "not.md", "md", "Ek metni", truncated=False)
        await uow.attachments.link([attachment.id], chat.id, 0)
        return chat.id


async def _limit(app, limit: Limit, value: int | None) -> None:
    async with app.side.scope(app.side.acme) as uow:
        if value is not None:
            await uow.limits.change(app.side.acme, limit, value, "kc-ops", "sözleşme testi")
        elif limit in await uow.limits.overrides(app.side.acme):
            await uow.limits.reset(app.side.acme, limit, "kc-ops", "sözleşme testi")


async def _audit(app, project_id) -> list[tuple[str, dict]]:
    side = app.side
    if side.fake:
        return [(a, d) for t, a, r, d in side.world.audit if t == side.acme and r == str(project_id)]
    rows = await sql(side, side.acme, "SELECT action, detail FROM audit_log WHERE tenant_id = :t AND resource = :r "
                                      "ORDER BY id", r=str(project_id))
    return [(r.action, r.detail if isinstance(r.detail, dict) else json.loads(r.detail)) for r in rows]


async def test_access_table_over_every_operation(app):
    """Yetki tablosu × bütün işlemler. Beklenti: None = geçer."""
    async with made(app.side) as m:
        tag = uuid4().hex[:8]
        owner, editor = await m.person(role=Role.MEMBER), await m.person(role=Role.MEMBER)
        viewer = await m.person(role=Role.MEMBER, groups=effective_groups([f"{tag}/finans/muhasebe"]))
        both = await m.person(role=Role.MEMBER, groups=effective_groups([f"{tag}/finans"]))
        colleague, admin = await m.person(role=Role.MEMBER), await m.person(role=Role.ADMIN)
        stranger = await m.person(app.side.globex)
        shared, public = [await app.projects.create(owner, n, "Talimat") for n in ("Paylaşılan", "Kuruma açık")]
        async with app.side.scope(app.side.acme) as uow:                          # açma izni bu testin konusu değil
            await uow.project_shares.add(public.id, EVERYONE)
        await _share(app, owner, shared.id, ProjectShare(EDIT, await _uid(app, editor)),
                     ProjectShare(VIEW, group_path=f"{tag}/finans"),              # üst grup: muhasebe'ye iner
                     ProjectShare(EDIT, await _uid(app, both)))                   # kişi + grup: geniş olan
        prompt = {p.id: await app.prompts.create(owner, p.id, "Prompt", "Metin") for p in (shared, public)}

        async def table(who, project, expected: dict[str, tuple[str, int] | None]) -> None:
            pid, unknown = project.id, uuid4()
            calls = {
                "read": [lambda: app.projects.get(who, pid), lambda: app.prompts.list(who, pid),
                         lambda: app.chats.list(who, None, pid)],
                "edit": [lambda: app.projects.update(who, pid, name="Yeni ad"),
                         lambda: app.projects.update(who, pid, instructions=f"Talimat {uuid4()}"),
                         lambda: app.prompts.create(who, pid, "x", "x"),
                         lambda: app.prompts.update(who, pid, prompt[pid].id, name="x")],
                "own": [lambda: app.shares.list(who, pid)],
            }
            for kind, operations in calls.items():
                for call in operations:
                    if expected[kind] is None:
                        await call()
                    else:
                        await fails(call(), expected[kind])
            if expected["own"] is not None:                                       # geçerse veriyi değiştirir
                await fails(app.shares.replace(who, pid, 1, []), expected["own"])
                await fails(app.projects.delete(who, pid), expected["own"])
            if expected["edit"] is not None:
                await fails(app.prompts.delete(who, pid, prompt[pid].id), expected["edit"])
            await fails(app.projects.get(who, unknown), MISSING)

        nothing = dict.fromkeys(("read", "edit", "own"), MISSING)
        for who, project, expected in (
                (owner, shared, dict.fromkeys(("read", "edit", "own"))),
                (editor, shared, {"read": None, "edit": None, "own": FORBIDDEN}),
                (both, shared, {"read": None, "edit": None, "own": FORBIDDEN}),
                (viewer, shared, {"read": None, "edit": FORBIDDEN, "own": FORBIDDEN}),
                (colleague, public, {"read": None, "edit": FORBIDDEN, "own": FORBIDDEN}),
                (colleague, shared, nothing), (admin, shared, nothing), (stranger, shared, nothing),
                (stranger, public, nothing)):
            await table(who, project, expected)
        for who, access in ((owner, ProjectAccess.OWNER), (editor, ProjectAccess.EDIT), (viewer, ProjectAccess.VIEW)):
            assert (await app.projects.get(who, shared.id)).access is access
        for who in (colleague, admin, stranger):                                  # ayrılma: erişimi olmayana 404
            await fails(app.shares.leave(who, shared.id), MISSING)
        for who in (owner, viewer):                                               # doğrudan satırı yok
            await fails(app.shares.leave(who, shared.id), FORBIDDEN)
        seen = await app.projects.get(viewer, shared.id)                          # sahibin dışındakine yalnızca sayı
        assert (seen.sharing, seen.can_leave) == (ProjectSharing(2, 1, False, editors=True), False)
        assert seen.owner_email == f"{owner.subject}@soz.test"
        assert (await app.projects.get(owner, shared.id)).owner_email is None


async def test_tabs_list_only_others_projects(app):
    async with made(app.side) as m:
        group = f"{uuid4().hex[:8]}/satis"
        owner, me = await m.person(role=Role.ADMIN), await m.person(role=Role.MEMBER, groups=effective_groups([group]))
        direct = await app.projects.create(owner, "Doğrudan", "İlk satır\nİkinci satır")
        by_group, public = await app.projects.create(owner, "Grupla"), await app.projects.create(owner, "Kuruma açık")
        await app.projects.create(owner, "Özel")
        mine = await app.projects.create(me, "Benim")
        await _share(app, owner, direct.id, ProjectShare(EDIT, await _uid(app, me)))
        await _share(app, owner, by_group.id, ProjectShare(VIEW, group_path=group))
        await _share(app, owner, public.id, EVERYONE)
        shared = await app.shares.shared(me, SharedScope.SHARED)
        assert not shared.truncated
        assert [(c.name, c.summary, c.access, c.can_leave, c.owner_email) for c in shared.items] == [
            ("Grupla", "", ProjectAccess.VIEW, False, f"{owner.subject}@soz.test"),
            ("Doğrudan", "İlk satır", ProjectAccess.EDIT, True, f"{owner.subject}@soz.test")]
        org = {c.id for c in (await app.shares.shared(me, SharedScope.ORG)).items}
        assert public.id in org and not org & {direct.id, by_group.id, mine.id}
        assert public.id not in {c.id for c in (await app.shares.shared(owner, SharedScope.ORG)).items}
        assert [p.id for p in await app.projects.list(me)] == [mine.id]
        await app.shares.leave(me, direct.id)
        assert [c.id for c in (await app.shares.shared(me, SharedScope.SHARED)).items] == [by_group.id]


async def test_list_is_truncated_at_the_limit(app, monkeypatch):
    monkeypatch.setattr("modules.conversations.services.project_shares.LIST_LIMIT", 1)
    async with made(app.side) as m:
        owner, me = await m.person(), await m.person()
        for name in ("Bir", "İki"):
            project = await app.projects.create(owner, name)
            await _share(app, owner, project.id, ProjectShare(VIEW, await _uid(app, me)))
        found = await app.shares.shared(me, SharedScope.SHARED)
        assert [c.name for c in found.items] == ["İki"] and found.truncated


async def test_opening_to_the_org_needs_the_permission(app):
    async with made(app.side) as m:
        member, admin, friend = await m.person(role=Role.MEMBER), await m.person(role=Role.ADMIN), await m.person()
        project = await app.projects.create(member, "Üyenin")
        await fails(_share(app, member, project.id, EVERYONE), FORBIDDEN)
        assert (await app.shares.list(member, project.id)).shares == ()                    # hiçbir şey yazılmadı
        async with app.side.scope(app.side.acme) as uow:                                   # izin sonradan alınmış gibi
            await uow.project_shares.add(project.id, EVERYONE)
        person = ProjectShare(EDIT, await _uid(app, friend))
        await _share(app, member, project.id, EVERYONE, person)                            # açıkken ötekiler değişir
        assert (await _share(app, member, project.id, person)).shares == (person,)         # kapatmak serbest
        await fails(_share(app, member, project.id, person, EVERYONE), FORBIDDEN)          # yeniden açamaz
        own = await app.projects.create(admin, "Yöneticinin")
        assert (await _share(app, admin, own.id, EVERYONE)).shares == (EVERYONE,)
        assert [a for a, _ in await _audit(app, project.id)] == [
            "project.created", "project.shared", "project.org_closed"]
        assert [a for a, _ in await _audit(app, own.id)] == ["project.created", "project.org_opened"]


async def test_versions_reject_stale_writes(app):
    async with made(app.side) as m:
        owner, editor = await m.person(), await m.person()
        project = await app.projects.create(owner, "Bütçe", "Bir")
        person = ProjectShare(EDIT, await _uid(app, editor))
        listed = await app.shares.replace(owner, project.id, project.version, [person])
        assert listed.version == project.version + 1
        assert (await app.shares.replace(owner, project.id, listed.version, [person])).version == listed.version
        await fails(app.projects.update(editor, project.id, instructions="İki", version=project.version), CONFLICT)
        assert app.guard.calls[-1][3] == "Bir"                                             # denetime gitmeden reddedildi
        edited = await app.projects.update(editor, project.id, instructions="İki", version=listed.version)
        assert (edited.version, edited.access) == (listed.version + 1, ProjectAccess.EDIT)
        await fails(app.shares.replace(owner, project.id, listed.version, []), CONFLICT)
        prompt = await app.prompts.create(owner, project.id, "Ad", "Metin")
        renamed = await app.prompts.update(editor, project.id, prompt.id, name="Yeni", version=prompt.version)
        assert renamed.version == prompt.version + 1
        await fails(app.prompts.update(owner, project.id, prompt.id, body="x", version=prompt.version), CONFLICT)
        assert (await app.prompts.update(owner, project.id, prompt.id, body="Son")).body == "Son"
        await app.shares.leave(editor, project.id)
        current = await app.projects.get(owner, project.id)
        await fails(app.shares.replace(owner, project.id, edited.version, [person]), CONFLICT)   # geri eklenmez
        assert current.sharing is None and current.version == edited.version + 1
        await fails(app.projects.get(editor, project.id), MISSING)


async def test_access_revoked_while_the_guard_checks(app):
    """security bulgu 5: denetim işlem dışında sürerken yetki kalkar → hiçbir şey yazılmaz."""
    async with made(app.side) as m:
        owner, editor = await m.person(), await m.person()
        project = await app.projects.create(owner, "Bütçe", "Eski")
        person = await _uid(app, editor)
        for left, expected in (((), MISSING), ((ProjectShare(VIEW, person),), FORBIDDEN)):
            await _share(app, owner, project.id, ProjectShare(EDIT, person))

            async def revoke(remaining=left):
                await _share(app, owner, project.id, *remaining)
            app.guard.during = revoke
            await fails(app.projects.update(editor, project.id, instructions="Yeni"), expected)
            app.guard.during = None
            seen = await app.projects.get(owner, project.id)
            assert (seen.instructions, seen.instructions_by_other) == ("Eski", False)
            await _share(app, owner, project.id)


async def test_versionless_rename_does_not_overwrite(app):
    """security bulgu 5: sürümsüz ad değişikliği iki işlem arasında yazılan talimatı ezmez (409)."""
    async with made(app.side) as m:
        owner = await m.person()
        project = await app.projects.create(owner, "Bütçe", "Zararlı")
        opened = [0]

        @asynccontextmanager
        async def interleaved(tenant):
            opened[0] += 1
            if opened[0] == 2:                                                              # yazma işleminden hemen önce
                await app.projects.update(owner, project.id, instructions="Temiz")
            async with app.side.scope(tenant) as uow:
                yield uow
        await fails(ProjectService(interleaved, app.guard).update(owner, project.id, name="Yeni ad"), CONFLICT)
        seen = await app.projects.get(owner, project.id)
        assert (seen.name, seen.instructions) == ("Bütçe", "Temiz")


async def test_instructions_by_other_follows_the_last_writer(app):
    """security bulgu 1: başkasının yazdığı talimatın işareti ayrılmayla ya da ad değişikliğiyle kalkmaz."""
    async with made(app.side) as m:
        owner, editor = await m.person(), await m.person()
        project = await app.projects.create(owner, "Bütçe", "Sahibin metni")

        async def flag() -> bool:
            return (await app.projects.get(owner, project.id)).instructions_by_other
        await _share(app, owner, project.id, ProjectShare(EDIT, await _uid(app, editor)))
        await app.projects.update(editor, project.id, name="Ad")
        await app.projects.update(editor, project.id, instructions="Sahibin metni")          # değişmedi
        assert not await flag()
        await app.projects.update(editor, project.id, instructions="Düzenleyenin metni")
        assert await flag()
        await app.shares.leave(editor, project.id)
        await app.projects.update(owner, project.id, name="Sahibin adı", instructions="Düzenleyenin metni")
        assert await flag()
        await _limit(app, Limit.PROJECT_SHARES_MAX, 0)                                      # paylaşım kapalı: işaret sürer
        try:
            assert await flag()
        finally:
            await _limit(app, Limit.PROJECT_SHARES_MAX, None)
        await app.projects.update(owner, project.id, instructions="Sahibin yeni metni")
        assert not await flag()


async def test_closed_sharing_hides_and_returns(app):
    async with made(app.side) as m:
        owner, friend, reader = await m.person(), await m.person(), await m.person()
        project, public = await app.projects.create(owner, "Bütçe"), await app.projects.create(owner, "Açık")
        await _share(app, owner, project.id, ProjectShare(EDIT, await _uid(app, friend)))
        await _share(app, owner, public.id, EVERYONE)
        await _limit(app, Limit.PROJECT_SHARES_MAX, 0)
        try:
            for who, pid in ((friend, project.id), (reader, public.id)):
                await fails(app.projects.get(who, pid), MISSING)
                await fails(app.chats.list(who, None, pid), MISSING)
            for pid in (project.id, uuid4()):                                               # kimlikten bağımsız
                for call in (app.shares.list(owner, pid), app.shares.replace(owner, pid, 1, []),
                             app.shares.leave(friend, pid)):
                    await fails(call, DISABLED)
            for call in (app.shares.shared(friend, SharedScope.SHARED), app.shares.candidates(owner, "ab")):
                await fails(call, DISABLED)
            assert (await app.projects.get(owner, project.id)).sharing is None
            await app.projects.update(owner, project.id, instructions="Temizlendi")          # olay adımı: sahip yazar
        finally:
            await _limit(app, Limit.PROJECT_SHARES_MAX, None)
        assert (await app.projects.get(friend, project.id)).access is ProjectAccess.EDIT     # satırlar silinmedi
        assert (await app.projects.get(reader, public.id)).access is ProjectAccess.VIEW
        await _limit(app, Limit.PROJECTS_PER_USER, 0)
        try:
            for call in (app.shares.list(owner, project.id), app.shares.candidates(owner, "ab"),
                         app.shares.shared(friend, SharedScope.ORG)):
                await fails(call, ("projects_disabled", 403))
        finally:
            await _limit(app, Limit.PROJECTS_PER_USER, None)


async def test_unknown_subjects_and_limit(app):
    """security şart 2.2: başka kurumun gerçek kişisi, hiç olmayan kişiyle aynı yanıtı alır."""
    async with made(app.side) as m:
        group = f"{uuid4().hex[:8]}/ik"
        owner, friend = await m.person(), await m.person(groups=(group,))
        stranger = await m.person(app.side.globex, groups=(f"{group}-yabanci",))
        project, friend_id = await app.projects.create(owner, "Bütçe"), await _uid(app, friend)
        answers = []
        for unknown in (await _uid(app, stranger), uuid4()):
            with pytest.raises(AppError) as e:
                await _share(app, owner, project.id, ProjectShare(VIEW, friend_id), ProjectShare(VIEW, unknown))
            answers.append((e.value.code, e.value.status, e.value.message, e.value.details))
        assert answers[0] == answers[1] and answers[0][1] == 422
        assert answers[0][3] == [{"field": "users.1", "issue": "not_found"}]
        await fails(_share(app, owner, project.id, ProjectShare(VIEW, group_path=f"{group}-yabanci")), INVALID)
        await fails(_share(app, owner, project.id, ProjectShare(VIEW, await _uid(app, owner))), INVALID)
        await _limit(app, Limit.PROJECT_SHARES_MAX, 1)
        try:
            await fails(_share(app, owner, project.id, ProjectShare(VIEW, friend_id),
                               ProjectShare(VIEW, group_path=group)), INVALID)
            await _share(app, owner, project.id, ProjectShare(VIEW, friend_id), EVERYONE)     # tüm kurum sayılmaz
        finally:
            await _limit(app, Limit.PROJECT_SHARES_MAX, None)
        assert [s.subject for s in (await app.shares.list(owner, project.id)).shares] == [
            f"user:{friend_id}", "everyone"]


async def test_deleting_the_project_keeps_others_chats(app):
    """security şart 2.4: yalnızca sahibin sohbetleri gider; sayaç ve süzgeç kişiye özel."""
    async with made(app.side) as m:
        owner, friend = await m.person(), await m.person()
        project = await app.projects.create(owner, "Bütçe")
        await _share(app, owner, project.id, ProjectShare(VIEW, await _uid(app, friend)))
        mine, theirs = await _chat(app, owner, project.id), await _chat(app, friend, project.id)
        for who, chat in ((owner, mine), (friend, theirs)):
            assert (await app.projects.get(who, project.id)).conversation_count == 1
            assert [c.id for c in await app.chats.list(who, None, project.id)] == [chat]
        assert await app.projects.delete(owner, project.id) == 1
        async with app.side.scope(app.side.acme) as uow:
            assert await uow.conversations.get(await user_id(uow, owner), mine) is None
            kept = await uow.conversations.get(await user_id(uow, friend), theirs)
            assert kept is not None and kept.project_id is None
            assert [a.filename for a in await uow.attachments.for_conversation(theirs)] == ["not.md"]
        assert (await _audit(app, project.id))[-1] == (
            "project.deleted", {"by": owner.subject, "conversations": 1, "other_conversations": 1})


async def test_group_deletion_removes_the_share(app):
    async with made(app.side) as m:
        root = uuid4().hex[:8]
        owner = await m.person()
        member = await m.person(groups=effective_groups([f"{root}/ik/bordro"]))
        project = await app.projects.create(owner, "Bütçe")
        listed = await _share(app, owner, project.id, ProjectShare(EDIT, group_path=f"{root}/ik/bordro"), EVERYONE)
        async with app.side.scope(app.side.acme) as uow:
            [refs] = [r for r in uow.group_references if r.kind == "project"]
            assert await refs.count(f"{root}/i") == 0 and await refs.count(f"{root}/ik") == 1
            assert await refs.sole_use(f"{root}/ik") == 0
            assert await refs.granted(effective_groups([f"{root}/ik/bordro"])) == []           # yöneticiye ad sızmaz
            assert await refs.remove(f"{root}/ik") == 1
        after = await app.shares.list(owner, project.id)                                     # aynı adlı grup devralmaz
        assert (after.shares, after.version) == ((EVERYONE,), listed.version + 1)
        assert (await app.projects.get(member, project.id)).access is ProjectAccess.VIEW


async def test_candidates_are_limited_and_exclude_self(app, caplog):
    caplog.set_level(logging.DEBUG)
    async with made(app.side) as m:
        me, friend = await m.person(role=Role.MEMBER), await m.person()
        found = await app.shares.candidates(me, friend.subject)
        assert [email for _, email in found.people] == [f"{friend.subject}@soz.test"]
        assert (await app.shares.candidates(me, me.subject)).people == ()                    # kendisi önerilmez
        for query in (" x ", "x" * 101):
            await fails(app.shares.candidates(me, query), INVALID)
        await _limit(app, Limit.PROJECT_SHARE_SEARCH_PER_MINUTE, 5)
        try:
            await app.shares.candidates(me, friend.subject)
            await fails(app.shares.candidates(me, friend.subject), ("rate_limited", 429))
            await app.shares.candidates(friend, me.subject)                                  # sınır kişi başına
        finally:
            await _limit(app, Limit.PROJECT_SHARE_SEARCH_PER_MINUTE, None)
        assert friend.subject not in caplog.text


async def test_one_letter_before_the_at_sign_finds_nobody(app):
    """security teslim bulgusu: en az iki karakter kuralı `a@` ile aşılmaz; tam adres bulunur."""
    async with made(app.side) as m:
        me, friend = await m.person(role=Role.MEMBER), await m.person()
        first = friend.subject[0]
        for query in (f"{first}@", f" {first} @", f"{first}@soz.test"):
            assert (await app.shares.candidates(me, query)).people == (), query
        for query in (f"{friend.subject}@", f"{friend.subject}@soz.test"):
            assert [i for i, _ in (await app.shares.candidates(me, query)).people] == [await _uid(app, friend)]


async def test_audit_and_logs_carry_no_content(app, caplog):
    caplog.set_level(logging.DEBUG, logger="hisar")
    async with made(app.side) as m:
        owner, friend = await m.person(), await m.person()
        project = await app.projects.create(owner, "Gizli proje", "Gizli talimat")
        friend_id = await _uid(app, friend)
        await _share(app, owner, project.id, ProjectShare(VIEW, friend_id))
        await _share(app, owner, project.id, ProjectShare(EDIT, friend_id), EVERYONE)
        await app.projects.update(friend, project.id, instructions="Gizli düzenleme")
        await app.shares.leave(friend, project.id)
        await app.projects.delete(owner, project.id)
        audit = await _audit(app, project.id)
        assert [a for a, _ in audit] == ["project.created", "project.shared", "project.shared", "project.org_opened",
                                         "project.updated", "project.left", "project.deleted"]
        subject = f"user:{friend_id}"
        assert audit[1][1]["changes"] == [{"subject": subject, "from": None, "to": "view"}]
        assert audit[2][1]["changes"] == [{"subject": subject, "from": "view", "to": "edit"}]
        assert audit[4][1]["by"] == audit[5][1]["by"] == friend.subject                      # düzenleyen yazılır
        for secret in ("Gizli", "@soz.test"):
            assert secret not in repr(audit) and secret not in caplog.text
