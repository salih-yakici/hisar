"""Silinen sohbetin çalışma alanı arşivi (CAK; ANAYASA §9 sözleşme testi, sahte ve Postgres kapsamı): tekil, toplu ve
proje silmede yalnız silinen konuşmaların arşivi gider; kimlikler silen ifadeden, silme işlemden sonra. Depo
erişilemezse istek başarılı kalır, hata kimliksiz sayılır (kalanı süpürücü siler). Asistan / koleksiyon silme:
`test_image_events.py`."""
import logging
from types import SimpleNamespace

import pytest

from hisar_core.errors import AppError
from modules.conversations.contract import GENERAL
from modules.conversations.services.conversations import ConversationService
from modules.conversations.services.projects import ProjectService
from modules.sandbox.contract import workspace_key
from tests.contracts.conversations.fakes import FakeGuardChecks
from tests.contracts.conversations.support import made, make_side, user_id
from tests.contracts.sandbox.fakes import FakeSandboxFiles


@pytest.fixture(params=["sahte", "postgres"])
def parts(request):
    side, files = make_side(request), FakeSandboxFiles()
    return SimpleNamespace(side=side, files=files, chats=ConversationService(side.scope, None, files=files),  # type: ignore[arg-type]
                           projects=ProjectService(side.scope, FakeGuardChecks(), files=files))


async def _chat(p, who, project_id=None):
    """Sohbet ve arşivi → (kimlik, anahtar)."""
    async with p.side.scope(who.tenant_id) as uow:
        chat = await uow.conversations.create(await user_id(uow, who), GENERAL, "Sohbet", project_id=project_id)
    key = workspace_key(who.tenant_id, chat.id)
    await p.files.put_raw(key, b"arsiv", "application/gzip")
    return chat.id, key


async def test_single_and_bulk_delete_release_only_own_workspaces(parts):
    async with made(parts.side) as m:
        owner, someone = await m.person(), await m.person()
        (first, _), (_, second), (_, third) = [await _chat(parts, owner) for _ in range(3)]
        theirs, their_key = await _chat(parts, someone)
        with pytest.raises(AppError) as e:                                  # başkasının sohbeti: 404, arşivi durur
            await parts.chats.delete(owner, theirs)
        assert e.value.status == 404 and their_key in parts.files.objects
        await parts.chats.delete(owner, first)
        assert set(parts.files.objects) == {second, third, their_key}
        assert await parts.chats.delete_all(owner) == 2
        assert set(parts.files.objects) == {their_key}


async def test_project_delete_releases_the_owners_workspaces(parts):
    async with made(parts.side) as m:
        owner = await m.person()
        project = await parts.projects.create(owner, "Bütçe")
        for _ in range(2):
            await _chat(parts, owner, project.id)
        _, outside = await _chat(parts, owner)
        assert await parts.projects.delete(owner, project.id) == 2
        assert set(parts.files.objects) == {outside}


async def test_store_failure_is_counted_without_ids(parts, caplog):
    async with made(parts.side) as m:
        owner = await m.person()
        chat, key = await _chat(parts, owner)
        parts.files.down = True
        with caplog.at_level(logging.WARNING, logger="hisar.conversations"):
            await parts.chats.delete(owner, chat)
        assert key in parts.files.objects and await parts.chats.list(owner, None) == []
    [record] = [r for r in caplog.records if r.getMessage() == "conversations.workspace_delete_failed"]
    assert (record.objects, record.code, record.exc_info) == (1, "storage_unavailable", None)
    assert str(chat) not in str(record.__dict__)
