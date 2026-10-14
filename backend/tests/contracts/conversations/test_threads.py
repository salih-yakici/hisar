"""conversations `Threads` (ANAYASA §9 sözleşme testi; AP adım 2). Aynı testler sahteye ve Postgres uygulamasına.

Kullanıcı tarafı — harness (Agent Protocol thread uçları) şuna dayanır:
- thread yalnızca sahibine (anahtar izi) görünür; başkasının thread'i okunamaz, güncellenemez, silinemez (yok sayılır);
- aynı kimlikle ikinci thread `thread_exists` (409), sahibi kim olursa olsun;
- arama: metadata içerme süzgeci, kimlik süzgeci, sıralama (eşitlikte kimlik), sayfalama; sayım aynı süzgeçle;
- metadata güncellemesi birleştirir; geçersiz metadata ValueError; iletiler eskiden yeniye;
- portal konuşmaları (kullanıcılı) hiçbir çağrıda görünmez.
"""
import uuid

import pytest
from sqlalchemy import text

from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from modules.conversations.adapters.pg_threads import PgThreads
from modules.conversations.contract import Threads
from tests.contracts.conversations.fakes import FakeThreads
from tests.db.test_chat_attachments import Published

KEY, OTHER_KEY = "a" * 24, "b" * 24


@pytest.fixture(params=["sahte", "postgres"])
async def threads(request, app_sessions, tenants):
    """→ (threads, kiracı, öteki kiracı); silme olayları `threads.events`'te"""
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    if request.param == "sahte":
        yield FakeThreads(), acme, globex
        return
    published = Published()
    created: list[tuple] = []

    class Tracking(PgThreads):
        async def create(self, tenant_id, owner, metadata, thread_id=None):
            t = await super().create(tenant_id, owner, metadata, thread_id)
            created.append((tenant_id, t.id))
            return t

    tracking = Tracking(app_sessions, lambda s: published)
    tracking.events = published.events
    yield tracking, acme, globex
    async with tenant_session(app_sessions, acme) as s:          # kendi satırlarını temizle
        for tenant, tid in created:
            if tenant == acme:
                await s.execute(text("DELETE FROM conversations WHERE tenant_id = :t AND id = :i"),
                                {"t": tenant, "i": tid})


async def test_owner_only_and_duplicate_id(threads):
    th, t, other = threads
    c: Threads = th
    made = await c.create(t, KEY, {"musteri": "acme"})
    assert made.metadata == {"musteri": "acme"} and made.message_count == 0 and made.assistant_id is None
    assert (await c.get(t, KEY, made.id)).id == made.id
    assert await c.get(t, OTHER_KEY, made.id) is None and await c.get(other, KEY, made.id) is None
    assert await c.update_metadata(t, OTHER_KEY, made.id, {"x": 1}) is None
    assert await c.delete(t, OTHER_KEY, made.id) is False
    fixed = uuid.uuid4()
    await c.create(t, KEY, {}, fixed)
    with pytest.raises(AppError) as e:
        await c.create(t, OTHER_KEY, {}, fixed)
    assert (e.value.code, e.value.status) == ("thread_exists", 409)
    assert await c.delete(t, KEY, made.id) is True and await c.get(t, KEY, made.id) is None
    assert [(e.NAME, e.tenant_id, e.thread_id) for e in th.events] == [
        ("conversations.thread_deleted", t, made.id)]                         # silinen thread için olay, bir kez


async def test_search_filters_sort_paging_and_count(threads):
    th, t, _other = threads
    tag = uuid.uuid4().hex[:8]
    first = await th.create(t, KEY, {"etiket": tag, "tur": "ik"})
    second = await th.create(t, KEY, {"etiket": tag, "tur": "satis"})
    third = await th.create(t, KEY, {"etiket": tag, "tur": "ik"})
    await th.create(t, OTHER_KEY, {"etiket": tag, "tur": "ik"})             # başka sahip
    mine = {"etiket": tag}
    assert [x.id for x in await th.search(t, KEY, metadata=mine, sort="created_at", descending=False)] == [
        first.id, second.id, third.id]
    assert [x.id for x in await th.search(t, KEY, metadata=mine | {"tur": "ik"}, sort="created_at",
                                          descending=False)] == [first.id, third.id]
    assert [x.id for x in await th.search(t, KEY, metadata=mine, sort="created_at", descending=True, limit=1,
                                          offset=1)] == [second.id]
    assert {x.id for x in await th.search(t, KEY, metadata=mine, ids=(first.id, uuid.uuid4()))} == {first.id}
    assert await th.count(t, KEY, mine) == 3 and await th.count(t, KEY, mine | {"tur": "satis"}) == 1
    assert [x.id for x in await th.search(t, KEY, metadata=mine, exclude=(second.id,), sort="created_at",
                                          descending=False)] == [first.id, third.id]
    assert await th.count(t, KEY, mine, exclude=(second.id,)) == 2 and await th.count(t, KEY, ids=(third.id,)) == 1
    updated = await th.update_metadata(t, KEY, first.id, {"tur": "hukuk", "yeni": True})
    assert updated.metadata == {"etiket": tag, "tur": "hukuk", "yeni": True}
    assert (await th.search(t, KEY, metadata=mine, limit=1))[0].id == first.id    # son güncellenen önce
    await th.touch(t, KEY, second.id)                                               # koşu: son etkinlik
    assert (await th.search(t, KEY, metadata=mine, limit=1))[0].id == second.id
    await th.touch(t, OTHER_KEY, third.id)                                          # başkasınınki değişmez
    assert (await th.search(t, KEY, metadata=mine, limit=1))[0].id == second.id


@pytest.mark.parametrize("bad", [{"ic": {"x": 1}}, {"": 1}, {"k": "x" * 5000}, ["liste"]])
async def test_invalid_metadata(threads, bad):
    th, t, _other = threads
    with pytest.raises(ValueError):
        await th.create(t, KEY, bad)
