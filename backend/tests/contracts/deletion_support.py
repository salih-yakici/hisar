"""Silme olaylarının sözleşme testleri için ortak kurulum (HS adım 3): gerçek Postgres + DBOS, portal-api'nin
olay tüketicileri. Her test kendi asistanını / koleksiyonunu açar; tohum veriye dokunmaz."""
from __future__ import annotations

import uuid
from contextlib import asynccontextmanager

from dbos import DBOS
from sqlalchemy import text

from apps.shared.wiring.events import EVENT_SUBSCRIPTIONS, EVENTS_QUEUE
from hisar_core import durable
from hisar_core.db import tenant_session
from hisar_core.durable import DbosJobs
from hisar_core.jobs import JobEvents, Queue
from hisar_core.processes import PORTAL_APP
from modules.conversations.workflows.events import ConversationEvents
from modules.evaluation.workflows.events import EvaluationEvents
from modules.studio.workflows.events import StudioEvents
from tests.workflow_instances import fresh


@asynccontextmanager
async def consumers(app_engine):
    await durable.launch(PORTAL_APP, app_engine, [Queue(EVENTS_QUEUE, worker_concurrency=2)],
                         instances=[fresh(ConversationEvents), fresh(EvaluationEvents), fresh(StudioEvents)])
    try:
        yield
    finally:
        await durable.shutdown()


async def world(sessions, tenant, user) -> dict:
    """Asistan + koleksiyon + bağ; asistanla ve koleksiyonla açılmış birer konuşma, her birinde geri bildirim;
    asistanın değerlendirme seti, sonuçlu bir koşusu ve kayıtlı araç şeması (H19)."""
    ids = {"assistant": uuid.uuid4(), "collection": uuid.uuid4(), "by_assistant": uuid.uuid4(),
           "by_collection": uuid.uuid4()}
    async with tenant_session(sessions, tenant) as s:
        await s.execute(text("INSERT INTO collections (id, tenant_id, name) VALUES (:id, :t, :n)"),
                        {"id": ids["collection"], "t": tenant, "n": f"olay-{ids['collection'].hex[:6]}"})
        await s.execute(text("INSERT INTO assistants (id, tenant_id, slug, name, definition) "
                             "VALUES (:id, :t, :slug, 'Olay', '{}'::jsonb)"),
                        {"id": ids["assistant"], "t": tenant, "slug": f"olay-{ids['assistant'].hex[:6]}"})
        await s.execute(text("INSERT INTO assistant_collections (tenant_id, assistant_id, collection_id) "
                             "VALUES (:t, :a, :c)"), {"t": tenant, "a": ids["assistant"], "c": ids["collection"]})
        for conv, kind, a, c in ((ids["by_assistant"], "assistant", ids["assistant"], None),
                                 (ids["by_collection"], "collection", None, ids["collection"])):
            await s.execute(text("INSERT INTO conversations (tenant_id, id, user_id, target_kind, assistant_id, "
                                 "collection_id, title, message_count) VALUES (:t, :id, :u, :k, :a, :c, 'x', 1)"),
                            {"t": tenant, "id": conv, "u": user, "k": kind, "a": a, "c": c})
            await s.execute(text("INSERT INTO conversation_messages (tenant_id, conversation_id, seq, role, content) "
                                 "VALUES (:t, :id, 0, 'assistant', 'cevap')"), {"t": tenant, "id": conv})
            await s.execute(text("INSERT INTO message_feedback (tenant_id, conversation_id, seq, user_id, "
                                 "assistant_id, collection_id, rating) VALUES (:t, :id, 0, :u, :a, :c, 1)"),
                            {"t": tenant, "id": conv, "u": user, "a": a, "c": c})
        await s.execute(text("INSERT INTO eval_cases (tenant_id, assistant_id, position, question, expected) "
                             "VALUES (:t, :a, 0, 'Soru?', 'Cevap')"), {"t": tenant, "a": ids["assistant"]})
        run = (await s.execute(text("INSERT INTO eval_runs (tenant_id, assistant_id, status, cases, actor, total) "
                                    "VALUES (:t, :a, 'done', '[]', '{}', 1) RETURNING id"),
                               {"t": tenant, "a": ids["assistant"]})).scalar_one()
        # Yan yana koşunun taban kolu (IAK): bağlı iki satır aynı silmeyle gider
        await s.execute(text("INSERT INTO eval_runs (tenant_id, assistant_id, status, cases, actor, total, "
                             "base_for_run_id) VALUES (:t, :a, 'done', '[]', '{}', 1, :r)"),
                        {"t": tenant, "a": ids["assistant"], "r": run})
        await s.execute(text("INSERT INTO eval_results (tenant_id, run_id, position, question, expected, refuse, "
                             "answer, verdict, passed) VALUES (:t, :r, 0, 'Soru?', 'Cevap', false, 'x', 'correct', "
                             "true)"), {"t": tenant, "r": run})
        await s.execute(text("INSERT INTO assistant_mock_tools (tenant_id, assistant_id, connection, tool, "
                             "input_schema) VALUES (:t, :a, 'jira', 'search', '{}')"),
                        {"t": tenant, "a": ids["assistant"]})
        ids["eval_run"] = run
    return ids


async def publish(sessions, client, tenant, event, delete_sql: str, target) -> None:
    """Sahibin silmesi gibi: kayıt silinir, olay aynı transaction'da yayımlanır."""
    async with tenant_session(sessions, tenant) as s:
        await s.execute(text(delete_sql), {"t": tenant, "id": target})
        await JobEvents(DbosJobs(s, client), EVENT_SUBSCRIPTIONS).publish(event)


async def wait(event) -> None:
    for sub in (x for x in EVENT_SUBSCRIPTIONS if x.event == event.NAME):
        await (await DBOS.retrieve_workflow_async(f"evt:{event.NAME}:{event.key}:{sub.workflow}")).get_result()


async def count(sessions, tenant, sql: str, **params) -> int:
    async with tenant_session(sessions, tenant) as s:
        return (await s.execute(text(sql), {"t": tenant, **params})).scalar()


async def tidy(sessions, tenant, ids: dict) -> None:
    """Testin kendi kalıntıları: öteki testlerin sayımlarını etkilemesin."""
    async with tenant_session(sessions, tenant) as s:
        for conv in (ids["by_assistant"], ids["by_collection"]):
            await s.execute(text("DELETE FROM conversations WHERE tenant_id = :t AND id = :c"), {"t": tenant, "c": conv})
        for table in ("eval_runs", "eval_cases", "assistant_mock_tools"):      # FK yok (göç 0054)
            await s.execute(text(f"DELETE FROM {table} WHERE tenant_id = :t AND assistant_id = :a"),
                            {"t": tenant, "a": ids["assistant"]})
        await s.execute(text("DELETE FROM assistants WHERE tenant_id = :t AND id = :a"),
                        {"t": tenant, "a": ids["assistant"]})
        await s.execute(text("DELETE FROM collections WHERE tenant_id = :t AND id = :c"),
                        {"t": tenant, "c": ids["collection"]})
