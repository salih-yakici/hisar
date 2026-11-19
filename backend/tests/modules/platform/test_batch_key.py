"""Toplu ses işi anahtarı (SES S5): kişinin kimliğiyle, grupsuz, 24 saatlik ve önbelleğe girmeyen yeni anahtar."""
import uuid

from modules.platform.adapters.call_keys import PlatformCallKeys
from modules.platform.contract import BATCH_KEY_TTL_S


class Issuer:
    def __init__(self):
        self.calls = []

    async def create_chat_key(self, team, tenant_id, slug, groups, ttl_s, **kw):
        self.calls.append((team, slug, groups, ttl_s, kw))
        return f"id-{len(self.calls)}", f"sk-{len(self.calls)}"


class Cache:
    async def get(self, *a):
        raise AssertionError("toplu iş anahtarı önbellekten okunmaz")

    async def put(self, *a):
        raise AssertionError("toplu iş anahtarı önbelleğe yazılmaz")


async def test_batch_key_is_fresh_long_lived_and_personal():
    issuer = Issuer()
    keys = PlatformCallKeys(issuer, Cache(), None)
    t = uuid.uuid4()
    assert await keys.batch_key(t, "team-1", "acme", "u-1") == "sk-1"
    assert await keys.batch_key(t, "team-1", "acme", "u-1") == "sk-2"
    assert issuer.calls[0] == ("team-1", "acme", (), BATCH_KEY_TTL_S, {"user": "u-1", "purpose": "portal-job"}) and BATCH_KEY_TTL_S == 86400
