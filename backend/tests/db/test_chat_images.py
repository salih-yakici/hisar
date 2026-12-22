"""Sohbet resmi (göç 0126, GR K6 / K8): resim satırı metinsiz ve sandbox anahtarsız (CHECK), RLS (başka kurum
görmez, yazamaz), saklama işi silinen konuşmaların resim anahtarlarını silen ifadenin anlık görüntüsünden toplar
(silinmeyenin resmi seçilmez), gönderilmemiş resmin anahtarı da toplanır; geri alma resim satırlarını siler, metin
eki kalır. Test sonunda şema yine head'de."""
import uuid
from datetime import timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from modules.conversations.adapters.pg_attachments import PgAttachmentRepository
from modules.conversations.adapters.pg_conversations import PgConversationRepository
from modules.conversations.adapters.pg_retention import PgConversationRetentionScope
from modules.conversations.contract import GENERAL, image_key
from tests.fixtures.db import _alembic, restore_head


class Published:
    def __init__(self):
        self.events = []

    async def publish(self, event):
        self.events.append(event)


def _key(tenant):
    return image_key(tenant, "kc-db", uuid.uuid4())


async def test_image_row_shape_rls_and_retention_keys(app_engine, tenants):
    acme, globex = tenants["acme"], tenants["globex"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    async with tenant_session(sessions, acme["tenant"]) as s:
        repo, convs = PgAttachmentRepository(s, acme["tenant"]), PgConversationRepository(s, acme["tenant"])
        old_conv = await convs.create(acme["user"], GENERAL, "Eski")
        new_conv = await convs.create(acme["user"], GENERAL, "Yeni")
        old_img = await repo.create_image(acme["user"], uuid.uuid4(), "eski.png", _key(acme["tenant"]))
        new_img = await repo.create_image(acme["user"], uuid.uuid4(), "yeni.png", _key(acme["tenant"]))
        stale = await repo.create_image(acme["user"], uuid.uuid4(), "gonderilmedi.png", _key(acme["tenant"]))
        assert (old_img.content, old_img.chars, old_img.doc_type, old_img.image) == ("", 0, "image", True)
        await repo.link([old_img.id], old_conv.id, 0)
        await repo.link([new_img.id], new_conv.id, 0)
        assert sorted(await repo.image_keys(acme["user"])) == sorted([old_img.image_key, new_img.image_key])
        assert await repo.image_keys(acme["user"], old_conv.id) == [old_img.image_key]
        await s.execute(text("UPDATE conversations SET updated_at = now() - interval '100 days' "
                             "WHERE tenant_id = :t AND id = :c"), {"t": acme["tenant"], "c": old_conv.id})
        await s.execute(text("UPDATE conversation_attachments SET created_at = now() - interval '2 days' "
                             "WHERE tenant_id = :t AND id = :id"), {"t": acme["tenant"], "id": stale.id})
    async with tenant_session(sessions, globex["tenant"]) as s:                   # RLS: görmez, yazamaz
        assert (await s.execute(text("SELECT count(*) FROM conversation_attachments WHERE image_key IS NOT NULL"))
                ).scalar() == 0
        assert await PgAttachmentRepository(s, globex["tenant"]).image_keys(acme["user"]) == []
    with pytest.raises(DBAPIError, match="row-level security"):
        async with tenant_session(sessions, globex["tenant"]) as s:
            await s.execute(text("""INSERT INTO conversation_attachments (tenant_id, user_id, filename, doc_type,
                                    chars, truncated, content, image_key)
                                    VALUES (:t, :u, 'x.png', 'image', 0, false, '', :k)"""),
                            {"t": acme["tenant"], "u": acme["user"], "k": _key(acme["tenant"])})
    for bad in ("content = 'metin', chars = 5", "raw_key = 'attachments/x', raw_expires_at = now()"):
        with pytest.raises(IntegrityError, match="conversation_attachments_image"):
            async with tenant_session(sessions, acme["tenant"]) as s:
                await s.execute(text(f"UPDATE conversation_attachments SET {bad} WHERE tenant_id = :t AND id = :id"),
                                {"t": acme["tenant"], "id": new_img.id})

    async with PgConversationRetentionScope(sessions, lambda s: Published())(acme["tenant"]) as store:
        assert await store.purge_conversations(timedelta(days=90)) >= 1
        assert await store.purge_pending_attachments(timedelta(hours=24)) >= 1
        released = store.released_images()
        assert old_img.image_key in released and stale.image_key in released
        assert new_img.image_key not in released                                    # silinmeyen konuşmanın resmi
        assert new_img.image_key in await store.image_keys()
    async with tenant_session(sessions, acme["tenant"]) as s:
        assert await PgConversationRepository(s, acme["tenant"]).delete(acme["user"], new_conv.id)


async def test_downgrade_drops_image_rows_and_keeps_text(migrated, owner_engine, app_engine, tenants):
    acme = tenants["acme"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    async with tenant_session(sessions, acme["tenant"]) as s:
        repo = PgAttachmentRepository(s, acme["tenant"])
        image = await repo.create_image(acme["user"], uuid.uuid4(), "a.png", _key(acme["tenant"]))
        note = await repo.create(acme["user"], "not.md", "md", "Metin", truncated=False)
    await owner_engine.dispose()
    await app_engine.dispose()                         # havuzdaki bağlantı ALTER TABLE kilidini bekletmesin
    try:
        _alembic(migrated, "downgrade", "0125")
        async with tenant_session(async_sessionmaker(owner_engine), acme["tenant"]) as s:
            ids = set((await s.execute(text("SELECT id FROM conversation_attachments WHERE id = ANY(:ids)"),
                                       {"ids": [image.id, note.id]})).scalars())
            columns = set((await s.execute(text(
                "SELECT column_name FROM information_schema.columns WHERE table_name = 'conversation_attachments'"
            ))).scalars())
        assert ids == {note.id} and "image_key" not in columns
        await owner_engine.dispose()
    finally:
        await restore_head(migrated, async_sessionmaker(owner_engine), tenants)
        async with tenant_session(sessions, acme["tenant"]) as s:
            repo = PgAttachmentRepository(s, acme["tenant"])
            await repo.delete_pending(acme["user"], note.id)
            await repo.delete_pending(acme["user"], image.id)
