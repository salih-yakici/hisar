"""Konuşma saklama (H17, ingest-worker'ın zamanlanmış işi) — sahte port'larla."""
import uuid
from contextlib import asynccontextmanager
from datetime import timedelta

from hisar_core.limits import Limit
from modules.conversations.services.retention import ConversationRetention

T = uuid.uuid4()


class Directory:
    async def tenant_ids(self):
        return [T]


class Limits:
    async def effective(self, tenant_id):
        return {Limit.CONVERSATION_RETENTION_DAYS: 30, Limit.CHAT_ATTACHMENT_RAW_TTL_H: 24,
                Limit.SANDBOX_OUTPUT_RETENTION_DAYS: 7}


def _scope(value):
    @asynccontextmanager
    async def scope(tenant_id):
        yield value
    return scope


async def test_conversations_are_purged_with_each_tenants_retention():
    """ADR-032: konuşma saklama süresi kurumun kısıtından (kurum bazında farklı olabilir)."""
    class Retention:
        ttls, cleared = [], 0

        async def purge_conversations(self, older_than):
            self.ttls.append(older_than)
            return 2

        async def purge_pending_attachments(self, older_than):
            assert older_than == timedelta(hours=24)
            return 1

        async def clear_expired_raw(self):
            self.cleared += 1
            return 0

        def released_images(self):
            return []

    store = Retention()
    assert await ConversationRetention(Directory(), _scope(store), Limits()).run() == 3
    assert store.ttls == [timedelta(days=30)] and store.cleared == 1
