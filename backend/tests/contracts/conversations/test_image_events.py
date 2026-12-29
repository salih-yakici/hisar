"""conversations olay tüketicileri ve sohbet resmi (GR, K8; teslim notu 4; ANAYASA §9 kullanıcı tarafı): gerçek
Postgres + DBOS, portal-api'nin `conversations.events` sınıfı, resim deposu bellek içi.

- `platform.user_removed` → çıkarılan kişinin `images/<kurum>/<kişi>/` öneki silinir; aynı kurumda başka kişinin ve
  başka kurumda aynı konunun öneki kalır; abonelik portal-api olay kuyruğunda (bileşim).
- `studio.assistant_deleted` → asistanla açılan konuşma satırlarıyla birlikte resim nesneleri de gider; koleksiyonla
  açılan konuşmanın resmi kalır. Asistan / koleksiyon silinince o konuşmaların çalışma alanı arşivi de gider (CAK).
"""
from __future__ import annotations

import uuid
from contextlib import asynccontextmanager

import pytest
from dbos import DBOS
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.portal_api.wiring.jobs import WORKFLOW_CLASSES
from apps.shared.wiring.events import EVENT_SUBSCRIPTIONS, EVENTS_QUEUE
from hisar_core import durable
from hisar_core.db import tenant_session
from hisar_core.durable import DbosJobs
from hisar_core.jobs import JobEvents, Queue
from hisar_core.processes import PORTAL_APP
from modules.conversations.contract import ON_ASSISTANT_DELETED, ON_COLLECTION_DELETED, ON_USER_REMOVED, image_key
from modules.conversations.workflows.events import ConversationEvents
from modules.knowledge.contract import CollectionDeleted
from modules.platform.contract import UserRemoved
from modules.sandbox.contract import workspace_key
from modules.studio.contract import AssistantDeleted
from tests.contracts.conversations.fakes import FakeImageStore
from tests.contracts.deletion_support import tidy, world
from tests.contracts.sandbox.fakes import FakeSandboxFiles
from tests.workflow_instances import fresh


def _only(workflow: str):
    subs = [s for s in EVENT_SUBSCRIPTIONS if s.workflow == workflow]
    assert len(subs) == 1 and (subs[0].app, subs[0].queue) == (PORTAL_APP, EVENTS_QUEUE)
    return subs


@asynccontextmanager
async def _consumer(app_engine, store, files=None):
    await durable.launch(PORTAL_APP, app_engine, [Queue(EVENTS_QUEUE, worker_concurrency=2)],
                         instances=[fresh(ConversationEvents, store, files)])
    try:
        yield
    finally:
        await durable.shutdown()


async def _publish(sessions, client, tenant, event, workflow, statement=None, target=None):
    async with tenant_session(sessions, tenant) as s:
        if statement:
            await s.execute(text(statement), {"t": tenant, "id": target})
        await JobEvents(DbosJobs(s, client), _only(workflow)).publish(event)
    return await (await DBOS.retrieve_workflow_async(f"evt:{event.NAME}:{event.key}:{workflow}")).get_result()


async def test_user_removed_deletes_only_that_persons_images(app_engine, urls, tenants):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    store, sessions = FakeImageStore(), async_sessionmaker(app_engine, expire_on_commit=False)
    gone, stays = f"kc-{uuid.uuid4().hex[:8]}", f"kc-{uuid.uuid4().hex[:8]}"
    doomed = [image_key(acme, gone, uuid.uuid4()) for _ in range(2)]
    kept = [image_key(acme, stays, uuid.uuid4()), image_key(globex, gone, uuid.uuid4())]
    for key in (*doomed, *kept):
        await store.put(key, b"webp")
    client = durable.make_client(urls["app"], instances=WORKFLOW_CLASSES)
    try:
        async with _consumer(app_engine, store):
            assert await _publish(sessions, client, acme, UserRemoved(acme, gone, uuid.uuid4()),
                                  ON_USER_REMOVED) == len(doomed)
            assert await _publish(sessions, client, acme, UserRemoved(acme, gone, uuid.uuid4()),
                                  ON_USER_REMOVED) == 0                        # ikinci kez: sonuç aynı
    finally:
        client.destroy()
    assert set(store.objects_by_key) == set(kept)


async def test_assistant_deleted_releases_images_of_its_conversations(app_engine, urls, tenants):
    acme = tenants["acme"]
    t, store = acme["tenant"], FakeImageStore()
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    ids = await world(sessions, t, acme["user"])
    keys = {}
    async with tenant_session(sessions, t) as s:
        for conv in ("by_assistant", "by_collection"):
            keys[conv] = image_key(t, "kc-olay", uuid.uuid4())
            await s.execute(text("""INSERT INTO conversation_attachments (tenant_id, user_id, filename, doc_type,
                                    chars, truncated, content, conversation_id, message_seq, image_key)
                                    VALUES (:t, :u, 'a.png', 'image', 0, false, '', :c, 0, :k)"""),
                            {"t": t, "u": acme["user"], "c": ids[conv], "k": keys[conv]})
            await store.put(keys[conv], b"webp")
    client = durable.make_client(urls["app"], instances=WORKFLOW_CLASSES)
    try:
        async with _consumer(app_engine, store):
            assert await _publish(sessions, client, t, AssistantDeleted(t, ids["assistant"]), ON_ASSISTANT_DELETED,
                                  "DELETE FROM assistants WHERE tenant_id = :t AND id = :id", ids["assistant"]) == 1
    finally:
        client.destroy()
    assert set(store.objects_by_key) == {keys["by_collection"]}
    await tidy(sessions, t, ids)


@pytest.mark.parametrize("kind", ["assistant", "collection"])
async def test_deleted_target_releases_workspaces_of_its_conversations(app_engine, urls, tenants, kind):
    acme, files = tenants["acme"], FakeSandboxFiles()
    t, sessions = acme["tenant"], async_sessionmaker(app_engine, expire_on_commit=False)
    ids = await world(sessions, t, acme["user"])
    keys = {conv: workspace_key(t, ids[conv]) for conv in ("by_assistant", "by_collection")}
    other = workspace_key(tenants["globex"]["tenant"], ids[f"by_{kind}"])                 # başka kurumun öneki
    for key in (*keys.values(), other):
        await files.put_raw(key, b"arsiv", "application/gzip")
    event, workflow = {"assistant": (AssistantDeleted(t, ids["assistant"]), ON_ASSISTANT_DELETED),
                       "collection": (CollectionDeleted(t, ids["collection"]), ON_COLLECTION_DELETED)}[kind]
    client = durable.make_client(urls["app"], instances=WORKFLOW_CLASSES)
    try:
        async with _consumer(app_engine, FakeImageStore(), files):
            assert await _publish(sessions, client, t, event, workflow,
                                  f"DELETE FROM {kind}s WHERE tenant_id = :t AND id = :id", ids[kind]) == 1
    finally:
        client.destroy()
    assert set(files.objects) == {other, *keys.values()} - {keys[f"by_{kind}"]}
    await tidy(sessions, t, ids)


async def test_recorded_result_without_ids_is_still_read():
    """CAK'tan önce yarıda kalmış iş akışı: kayıtlı işlem sonucu [sayı, resim anahtarları]; kurtarmada düşmez."""
    store, files = FakeImageStore(), FakeSandboxFiles()
    tenant, chat = uuid.uuid4(), uuid.uuid4()
    await store.put("images/eski", b"webp")
    await files.put_raw(workspace_key(tenant, chat), b"arsiv", "application/gzip")
    events = fresh(ConversationEvents, store, files)
    assert await events._released(str(tenant), *[2, ["images/eski"]]) == 2
    assert store.objects_by_key == {} and len(files.objects) == 1
    assert await events._released(str(tenant), *[1, [], [str(chat)]]) == 1
    assert files.objects == {}
