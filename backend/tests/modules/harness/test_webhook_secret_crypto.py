"""SG F1.7 (B8): webhook imza sırrı satırda şifreli (bağlam webhook kimliği); gönderici kasada çözer, eski düz kaydı
olduğu gibi kullanır; Redis'teki kısa ömürlü sohbet anahtarı şifreli, çözülemeyen değer ıska."""
import uuid

from hisar_core.crypto import LocalCrypto
from hisar_core.secretbox import SecretBox
from modules.harness.domain import webhook_delivery
from modules.harness.services.webhook_service import WebhookDeliverer
from modules.platform.adapters.redis_call_keys import RedisChatKeyStore


class TransitLike(LocalCrypto):
    """Transit biçimini taklit eder (bao: öneki), arkada SecretBox."""
    async def seal(self, plain, aad):
        return "bao:" + await super().seal(plain, aad)

    async def open(self, token, aad):
        return await super().open(token.removeprefix("bao:"), aad)


CRYPTO = TransitLike(SecretBox("w" * 40))


class Hooks:
    def __init__(self, secret, webhook_id):
        self.row = {"status": "pending", "webhook_status": "active", "payload": {"id": "evt_1"}, "attempts": 0,
                    "event": "run.completed", "url": "https://alici.example/h", "secret": secret,
                    "webhook_id": webhook_id}

    async def delivery(self, tenant_id, delivery_id):
        return self.row

    async def record(self, *a, **kw):
        return False


class Sender:
    headers = None

    async def post(self, url, raw, headers):
        Sender.headers = headers
        return True, None


class Limits:
    async def get(self, tenant_id, limit):
        return 3


async def test_deliverer_signs_with_decrypted_secret_and_accepts_legacy_plain():
    wid = uuid.uuid4()
    sealed = await CRYPTO.seal("imza-sirri", f"webhook:{wid}")
    raw = webhook_delivery.body({"id": "evt_1"})
    for stored in (sealed, "imza-sirri"):
        await WebhookDeliverer(Hooks(stored, wid), Sender(), Limits(), CRYPTO).deliver(uuid.uuid4(), uuid.uuid4())
        assert Sender.headers["X-Hisar-Signature"] == webhook_delivery.sign("imza-sirri", raw)


class FakeRedis:
    def __init__(self):
        self.data = {}

    async def get(self, k):
        return self.data.get(k)

    def pipeline(self, transaction):
        redis = self

        class Pipe:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *a):
                return False

            def set(self, k, v, ex):
                redis.data[k] = v

            async def execute(self):
                return None
        return Pipe()

    async def delete(self, k):
        self.data.pop(k, None)


async def test_chat_key_is_encrypted_in_redis_and_plain_legacy_is_a_miss():
    redis = FakeRedis()
    store = RedisChatKeyStore(redis, CRYPTO)
    t = uuid.uuid4()
    await store.put(t, "u-1", ("ik",), "kid", "sk-ham", 60)
    raw = next(v for k, v in redis.data.items() if not k.endswith(":id"))
    assert raw.startswith("bao:") and "sk-ham" not in raw
    assert await store.get(t, "u-1", ("ik",)) == "sk-ham"
    redis.data[next(k for k in redis.data if not k.endswith(":id"))] = "sk-duz-eski"
    assert await store.get(t, "u-1", ("ik",)) is None
