"""platform `CallKeys` (ANAYASA §9 sözleşme testi; DZ3 A1). `CallKeysAdapter` aynı testle iki depo bileşimine:
sahte (`FakeChatKeyStore`, `FakeRateLimiter`; portal testlerinin kullandığı) ve gerçek Redis (`RedisChatKeyStore`
şifreli, `RedisRateLimiter`; `tests/fixtures/redis.py`). LiteLLM anahtar yönetimi iki tarafta da
`FakeApiKeyGateway` — LiteLLM'in kendisi canlı testlerde (`tests/live/test_api_keys_live.py`).

Kullanıcı tarafı — portal sohbeti, değerlendirme ve ses (conversations, evaluation, voice) şuna dayanır:
- `admit`: dakikalık sınır kurum başına; dolunca `rate_limited` (429), öteki kurum etkilenmez;
- `key`: aynı (kişi, gruplar, rol) önbellekten aynı anahtar; grup kümesinin sırası önemsiz; başka grup ya da
  yönetici rolü ayrı anahtar; `renew` sonrası yeni anahtar üretilir ve öncekinin LiteLLM kaydı silinir;
- `fresh_key`, `task_key`, `batch_key` önbelleğe girmez (her çağrı yeni anahtar), önbellekteki anahtarı bozmaz;
- `judge_key` (KS K1, guard-service): kurum takımında, amaç `guard-judge`, tek model, çağrı anahtarı ömrü; (kurum,
  model) başına önbellekte (süresi dolunca yenisi, eskisinin kaydı silinir — `key` ile aynı yol); model değişince
  ayrı anahtar; kişinin anahtarını bozmaz.
"""
from uuid import uuid4

import pytest

from hisar_core.crypto import LocalCrypto
from hisar_core.errors import AppError
from hisar_core.ratelimit import RedisRateLimiter
from hisar_core.secretbox import SecretBox
from modules.platform.adapters.call_keys import CallKeysAdapter
from modules.platform.adapters.redis_call_keys import RedisChatKeyStore
from modules.platform.contract import CALL_KEY_TTL_S, GUARD_JUDGE_PURPOSE, CallKeys
from tests.contracts.platform.fakes import FakeApiKeyGateway, FakeChatKeyStore, FakeRateLimiter


@pytest.fixture(params=["sahte", "redis"])
def keys(request):
    gateway = FakeApiKeyGateway()
    if request.param == "sahte":
        return CallKeysAdapter(gateway, FakeChatKeyStore(), FakeRateLimiter()), gateway
    redis = request.getfixturevalue("redis")
    store = RedisChatKeyStore(redis, LocalCrypto(SecretBox("t" * 40)))
    return CallKeysAdapter(gateway, store, RedisRateLimiter(redis, f"sozlesme-{uuid4().hex[:8]}:")), gateway


async def test_admit_is_per_tenant(keys):
    svc, _ = keys
    calls: CallKeys = svc
    a, b = uuid4(), uuid4()
    for _ in range(2):
        await calls.admit(a, 2)
    with pytest.raises(AppError) as e:
        await calls.admit(a, 2)
    assert (e.value.code, e.value.status) == ("rate_limited", 429)
    await calls.admit(b, 2)                                       # öteki kurum etkilenmez


async def test_key_is_cached_per_variant_and_renewed(keys):
    svc, gateway = keys
    calls: CallKeys = svc
    t = uuid4()
    first = await calls.key(t, "takim", "acme", "ayse", ("ik", "hukuk"))
    assert await calls.key(t, "takim", "acme", "ayse", ("hukuk", "ik")) == first      # sıra önemsiz
    assert await calls.key(t, "takim", "acme", "ayse", ("ik",)) != first
    assert await calls.key(t, "takim", "acme", "ayse", ("ik", "hukuk"), manager=True) != first
    assert await calls.key(t, "takim", "acme", "mehmet", ("ik", "hukuk")) != first
    old_id = gateway.chat_secrets[first][0]
    await calls.renew(t, "ayse", ("hukuk", "ik"))
    second = await calls.key(t, "takim", "acme", "ayse", ("ik", "hukuk"))
    assert second != first
    assert old_id not in gateway.keys and gateway.chat_secrets[second][0] in gateway.keys   # eskisi silindi


async def test_uncached_keys_do_not_touch_the_cache(keys):
    svc, _ = keys
    calls: CallKeys = svc
    t = uuid4()
    cached = await calls.key(t, "takim", "acme", "ayse", ())
    fresh = {await calls.fresh_key(t, "takim", "acme", "ayse", ()) for _ in range(2)}
    tasks = {await calls.task_key(t, "takim", "acme", "ayse", (), manager=False, task_id=uuid4()) for _ in range(2)}
    batch = {await calls.batch_key(t, "takim", "acme", "ayse") for _ in range(2)}
    assert len(fresh) == len(tasks) == len(batch) == 2 and cached not in fresh | tasks | batch
    assert await calls.key(t, "takim", "acme", "ayse", ()) == cached


async def test_judge_key_per_tenant_and_model(keys):
    svc, gateway = keys
    calls: CallKeys = svc
    t, other = uuid4(), uuid4()
    personal = await calls.key(t, "takim", "acme", "ayse", ())
    first = await calls.judge_key(t, "takim", "hisar-qwen")
    assert await calls.judge_key(t, "takim", "hisar-qwen") == first
    assert gateway.model_keys == [("takim", t, GUARD_JUDGE_PURPOSE, ("hisar-qwen",), CALL_KEY_TTL_S)]
    assert await calls.judge_key(other, "takim-2", "hisar-qwen") != first          # kurum başına
    old_id = gateway.chat_secrets[first][0]
    second = await calls.judge_key(t, "takim", "hisar-yeni")                        # model değişti: ayrı anahtar
    assert second != first and gateway.keys[gateway.chat_secrets[second][0]].purpose == GUARD_JUDGE_PURPOSE
    assert old_id in gateway.keys                       # başka model: önbellek girdisi ayrı, kayıt silinmez
    assert await calls.key(t, "takim", "acme", "ayse", ()) == personal
    await svc.forget_judge_key(t, "hisar-yeni")                     # security B2: reddedilen anahtar önbellekten düşer
    third = await calls.judge_key(t, "takim", "hisar-yeni")
    assert third != second and await calls.judge_key(t, "takim", "hisar-qwen") == first
