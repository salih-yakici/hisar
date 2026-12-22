"""conversations sözleşme sahtesi: `FakeAttachments` (paket: `tests/contracts/conversations/fakes/__init__.py`)."""
from __future__ import annotations

from dataclasses import replace

from tests.contracts.core.fakes import now


class FakeAttachments:
    """Sohbet ekleri (ADR-038): kurum + sahip süzgeçli; konuşma silinince düşer (CASCADE taklidi)."""

    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id
        if not hasattr(world, "attachments"):
            world.attachments = {}

    def _alive(self):
        return {k: v for k, v in self._w.attachments.items()
                if v["tenant"] == self._t and (v["att"].conversation_id is None
                                               or v["att"].conversation_id in self._w.conversations)}

    async def create(self, user_id, filename, doc_type, content, truncated):
        from uuid import uuid4

        from modules.conversations.contract import Attachment
        att = Attachment(uuid4(), filename, doc_type, len(content), truncated, content, created_at=now())
        self._w.attachments[att.id] = {"tenant": self._t, "user": user_id, "att": att}
        return att

    async def create_image(self, user_id, attachment_id, filename, key):
        from modules.conversations.contract import Attachment
        att = Attachment(attachment_id, filename, "image", 0, False, "", created_at=now(), image_key=key)
        self._w.attachments[att.id] = {"tenant": self._t, "user": user_id, "att": att}
        return att

    async def image_keys(self, user_id, conversation_id=None, conversation_ids=None):
        return [v["att"].image_key for v in self._alive().values()
                if v["user"] == user_id and v["att"].image_key and v["att"].conversation_id is not None
                and conversation_id in (None, v["att"].conversation_id)
                and (conversation_ids is None or v["att"].conversation_id in conversation_ids)]

    async def pending(self, user_id, ids):
        alive = self._alive()
        return [alive[i]["att"] for i in ids
                if i in alive and alive[i]["user"] == user_id and alive[i]["att"].conversation_id is None]

    async def for_conversation(self, conversation_id):
        rows = [v["att"] for v in self._alive().values() if v["att"].conversation_id == conversation_id]
        return sorted(rows, key=lambda a: (a.message_seq, a.created_at))

    async def link(self, ids, conversation_id, seq):
        for i in ids:
            entry = self._w.attachments.get(i)
            if entry and entry["tenant"] == self._t and entry["att"].conversation_id is None:
                entry["att"] = replace(entry["att"], conversation_id=conversation_id, message_seq=seq)

    async def delete_pending(self, user_id, attachment_id):
        entry = self._alive().get(attachment_id)
        if entry is None or entry["user"] != user_id or entry["att"].conversation_id is not None:
            return None
        del self._w.attachments[attachment_id]
        return entry["att"]

    async def set_raw(self, attachment_id, key, ttl_h):
        from datetime import timedelta
        entry = self._w.attachments.get(attachment_id)
        if entry is None or entry["tenant"] != self._t:                       # Postgres: WHERE tenant_id AND id
            return
        entry["att"] = replace(entry["att"], raw_key=key, raw_expires_at=now() + timedelta(hours=ttl_h))
