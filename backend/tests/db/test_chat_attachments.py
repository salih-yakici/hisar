"""Sohbet ekleri (göç 0030, ADR-038): RLS, konuşma silinince CASCADE, hata ayıklama rolüne kapalı, gönderilmemiş
ek süpürücüyle silinir; gönderilmiş ek konuşmayla durur."""
from datetime import timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from modules.conversations.adapters.pg_attachments import PgAttachmentRepository
from modules.conversations.adapters.pg_conversations import PgConversationRepository
from modules.conversations.adapters.pg_retention import PgConversationRetentionScope
from modules.conversations.contract import GENERAL


class Published:
    """Olay yayımcısı (kayıt): konuşma saklaması API thread'i silince olay yayımlar (H20 adım 8c)."""

    def __init__(self):
        self.events = []

    async def publish(self, event):
        self.events.append(event)

async def test_attachment_lifecycle(app_engine, ro_engine, tenants):
    acme, globex = tenants["acme"], tenants["globex"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    async with tenant_session(sessions, acme["tenant"]) as s:
        repo = PgAttachmentRepository(s, acme["tenant"])
        sent = await repo.create(acme["user"], "notlar.md", "markdown", "Karar: Mart.", truncated=False)
        stale = await repo.create(acme["user"], "eski.txt", "text", "Eski", truncated=False)
        assert [a.id for a in await repo.pending(acme["user"], [sent.id, stale.id])] == [sent.id, stale.id]
        assert await repo.pending(globex["user"], [sent.id]) == []                      # başkasının
        conv = await PgConversationRepository(s, acme["tenant"]).create(acme["user"], GENERAL, "Notlar")
        await repo.link([sent.id], conv.id, 0)
        assert [(a.id, a.message_seq) for a in await repo.for_conversation(conv.id)] == [(sent.id, 0)]
        assert not await repo.delete_pending(acme["user"], sent.id)                     # gönderilmiş silinmez
        await s.execute(text("UPDATE conversation_attachments SET created_at = now() - interval '2 days' "
                             "WHERE tenant_id = :t"), {"t": acme["tenant"]})
    async with tenant_session(sessions, globex["tenant"]) as s:                       # RLS
        assert (await s.execute(text("SELECT count(*) FROM conversation_attachments"))).scalar() == 0
    async with PgConversationRetentionScope(sessions, lambda s: Published())(acme["tenant"]) as store:
        assert await store.purge_pending_attachments(timedelta(hours=24)) == 1           # yalnızca gönderilmemiş
    async with tenant_session(sessions, acme["tenant"]) as s:
        assert await PgConversationRepository(s, acme["tenant"]).delete(acme["user"], conv.id)
    async with tenant_session(sessions, acme["tenant"]) as s:                          # CASCADE
        assert (await s.execute(text("SELECT count(*) FROM conversation_attachments WHERE tenant_id = :t"),
                                {"t": acme["tenant"]})).scalar() == 0
    with pytest.raises(DBAPIError, match="permission denied"):
        async with ro_engine.connect() as conn:
            await conn.execute(text("SELECT content FROM conversation_attachments"))
