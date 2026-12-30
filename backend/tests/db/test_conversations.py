"""Portal konuşma geçmişi (göç 0022, ADR-032): kurum ayrımı RLS'te, kullanıcı ayrımı depoda; içerik hata
ayıklama rolüne kapalı; asistan/kullanıcı silinince CASCADE; süpürücü saklama süresi dolanı siler."""
from datetime import timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from modules.conversations.adapters.pg_conversations import PgConversationRepository
from modules.conversations.adapters.pg_retention import PgConversationRetentionScope
from modules.conversations.adapters.pg_threads import PgThreads
from modules.conversations.contract import StoredMessage, Target
from tests.db.test_chat_attachments import Published


async def _new(app_engine, ids, title="İzin sorusu"):
    async with tenant_session(async_sessionmaker(app_engine), ids["tenant"]) as s:
        repo = PgConversationRepository(s, ids["tenant"])
        conv = await repo.create(ids["user"], Target("assistant", ids["assistant"]), title)
        locked = await repo.get(ids["user"], conv.id, lock=True)
        await repo.append(locked, [StoredMessage(0, "user", "Yıllık izin kaç gün?"),
                                   StoredMessage(0, "assistant", "On dört gün [1].",
                                                 [{"n": 1, "filename": "izin.md"}])])
        return conv


async def test_owner_reads_tenant_isolated(app_engine, tenants):
    acme, globex = tenants["acme"], tenants["globex"]
    conv = await _new(app_engine, acme)
    async with tenant_session(async_sessionmaker(app_engine), acme["tenant"]) as s:
        repo = PgConversationRepository(s, acme["tenant"])
        (listed,) = await repo.list(acme["user"], Target("assistant", acme["assistant"]), 50)
        assert listed.message_count == 2 and listed.title == "İzin sorusu"
        msgs = await repo.messages(conv.id)
        assert [(m.seq, m.role) for m in msgs] == [(0, "user"), (1, "assistant")]
        assert msgs[1].sources == [{"n": 1, "filename": "izin.md"}]
        assert await repo.get(globex["user"], conv.id) is None                    # başka kullanıcı
    async with tenant_session(async_sessionmaker(app_engine), globex["tenant"]) as s:
        assert (await s.execute(text("SELECT count(*) FROM conversation_messages"))).scalar() == 0   # RLS


async def test_answer_is_saved_without_steps_the_database_rejects(app_engine, tenants, caplog):
    """KAY K1: jsonb'nin kabul etmediği adım (NaN, temizlenmemiş NUL ve vekil karakter) soru ve cevabın kaydını
    düşürmez; adımın içeriği loga girmez."""
    acme = tenants["acme"]
    for bad in (float("nan"), "a\x00b", "a\ud800b"):
        conv = await _new(app_engine, acme)
        async with tenant_session(async_sessionmaker(app_engine), acme["tenant"]) as s:
            repo = PgConversationRepository(s, acme["tenant"])
            locked = await repo.get(acme["user"], conv.id, lock=True)
            await repo.append(locked, [
                StoredMessage(0, "user", "Kur?"),
                StoredMessage(0, "assistant", "41.", steps=[{"tool": "x", "arguments": {"jql": "GİZLİ", "v": bad}, "ok": True}],
                              step_count=1, steps_ms=5)])
        async with tenant_session(async_sessionmaker(app_engine), acme["tenant"]) as s:
            repo = PgConversationRepository(s, acme["tenant"])
            saved = (await repo.messages(conv.id))[-1]
            assert (saved.seq, saved.content, saved.step_count, saved.steps_ms) == (3, "41.", None, None)
            assert await repo.steps(conv.id, 3) == []
    logs = [r for r in caplog.records if r.msg == "conversation.steps_not_saved"]
    assert len(logs) == 3 and "GİZLİ" not in caplog.text and not any(r.exc_info for r in logs)


async def test_debug_role_cannot_read_content(ro_engine, app_engine, tenants):
    await _new(app_engine, tenants["acme"])
    with pytest.raises(DBAPIError, match="permission denied"):
        async with ro_engine.connect() as conn:
            await conn.execute(text("SELECT content FROM conversation_messages"))


async def test_cascade_and_retention(app_engine, owner_engine, tenants):
    acme = tenants["acme"]
    conv = await _new(app_engine, acme)
    async with tenant_session(async_sessionmaker(owner_engine), acme["tenant"]) as s:
        await s.execute(text("UPDATE conversations SET updated_at = now() - interval '200 days' WHERE id = :c"),
                        {"c": conv.id})
    fresh = await _new(app_engine, acme, "Yeni")
    api_thread = await PgThreads(async_sessionmaker(app_engine, expire_on_commit=False)).create(
        acme["tenant"], "c" * 24, {})                                     # Agent Protocol thread'i (API anahtarı)
    async with tenant_session(async_sessionmaker(owner_engine), acme["tenant"]) as s:
        await s.execute(text("UPDATE conversations SET updated_at = now() - interval '200 days' WHERE id = :c"),
                        {"c": api_thread.id})
    published = Published()
    async with PgConversationRetentionScope(async_sessionmaker(app_engine, expire_on_commit=False),
                                            lambda s: published)(acme["tenant"]) as store:
        assert await store.purge_conversations(timedelta(days=90)) == 2
    # yalnızca API thread'i için olay: durumu harness'te (H20 adım 8c); portal konuşmasının harness izi yok
    assert [(e.NAME, e.thread_id) for e in published.events] == [("conversations.thread_deleted", api_thread.id)]
    async with tenant_session(async_sessionmaker(app_engine), acme["tenant"]) as s:
        left = {r.id for r in await s.execute(text("SELECT id FROM conversations"))}
        assert conv.id not in left and fresh.id in left
        assert (await s.execute(text("SELECT count(*) FROM conversation_messages WHERE conversation_id = :c"),
                                {"c": conv.id})).scalar() == 0
    # asistan silinince konuşma veritabanında kendiliğinden gitmez (FK yok, göç 0048): siler conversations'ın olay
    # tüketicisi (tests/contracts/studio). Paylaşılan test asistanı değil, geçici bir asistan.
    import uuid
    temp = uuid.uuid4()
    async with tenant_session(async_sessionmaker(app_engine), acme["tenant"]) as s:
        await s.execute(text("INSERT INTO assistants (id, tenant_id, slug, name, definition) "
                             "VALUES (:a, :t, 'gecici', 'Geçici', '{}'::jsonb)"), {"a": temp, "t": acme["tenant"]})
    doomed = await _new(app_engine, {**acme, "assistant": temp}, "Silinecek")
    async with tenant_session(async_sessionmaker(app_engine), acme["tenant"]) as s:
        await s.execute(text("DELETE FROM assistants WHERE id = :a"), {"a": temp})
    async with tenant_session(async_sessionmaker(app_engine), acme["tenant"]) as s:
        assert (await s.execute(text("SELECT count(*) FROM conversations WHERE id = :c"),
                                {"c": doomed.id})).scalar() == 1
        await s.execute(text("DELETE FROM conversations WHERE id = :c"), {"c": doomed.id})


async def test_summary_upsert_isolation_debug_role_and_cascade(app_engine, ro_engine, tenants):
    """AM2 (göç 0075): konuşma başına tek özet; daha eski kapsamlı yazım yenisini ezmez; kurum ayrımı RLS'te;
    hata ayıklama rolü okuyamaz; konuşma silinince özet gider."""
    acme, globex = tenants["acme"], tenants["globex"]
    conv = await _new(app_engine, acme)
    async with tenant_session(async_sessionmaker(app_engine), acme["tenant"]) as s:
        repo = PgConversationRepository(s, acme["tenant"])
        assert await repo.summary(conv.id) is None
        await repo.set_summary(conv.id, "Ankara: 120 uzak çalışan.", 1)
        await repo.set_summary(conv.id, "eski", 0)                           # geride kalan yazım ezmez
        assert await repo.summary(conv.id) == ("Ankara: 120 uzak çalışan.", 1)
        await repo.set_summary(conv.id, "yeni", 3)
        assert await repo.summary(conv.id) == ("yeni", 3)
    async with tenant_session(async_sessionmaker(app_engine), globex["tenant"]) as s:
        assert await PgConversationRepository(s, globex["tenant"]).summary(conv.id) is None      # RLS
    with pytest.raises(DBAPIError, match="permission denied"):
        async with ro_engine.connect() as conn:
            await conn.execute(text("SELECT summary FROM conversation_summaries"))
    async with tenant_session(async_sessionmaker(app_engine), acme["tenant"]) as s:
        repo = PgConversationRepository(s, acme["tenant"])
        assert await repo.delete(acme["user"], conv.id)
        assert (await s.execute(text("SELECT count(*) FROM conversation_summaries"))).scalar() == 0
