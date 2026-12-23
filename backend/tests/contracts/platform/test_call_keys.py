"""platform `CallKeys` (ANAYASA §9 sözleşme testi; DZ3 A1). `CallKeysAdapter` aynı testle iki depo bileşimine:
sahte (`FakeChatKeyStore`, `FakeRateLimiter`; portal testlerinin kullandığı) ve gerçek Redis (`RedisChatKeyStore`
şifreli, `RedisRateLimiter`; `tests/fixtures/redis.py`). LiteLLM anahtar yönetimi iki tarafta da
`FakeApiKeyGateway` — LiteLLM'in kendisi canlı testlerde (`tests/live/test_api_keys_live.py`).

Kullanıcı tarafı — portal sohbeti, değerlendirme ve ses (conversations, evaluation, voice) şuna dayanır:
- `admit`: dakikalık sınır kurum başına; dolunca `rate_limited` (429), öteki kurum etkilenmez;
- `key`: aynı (kişi, gruplar, rol) önbellekten aynı anahtar; grup kümesinin sırası önemsiz; başka grup ya da
  yönetici rolü ayrı anahtar; `renew` sonrası yeni anahtar üretilir ve öncekinin LiteLLM kaydı silinir;
- `fresh_key`, `task_key`, `batch_key`, `phone_key` önbelleğe girmez (her çağrı yeni anahtar), önbellekteki anahtarı bozmaz;
- `judge_key` (KS K1, guard-service): kurum takımında, amaç `guard-judge`, tek model, çağrı anahtarı ömrü; (kurum,
  model) başına önbellekte (süresi dolunca yenisi, eskisinin kaydı silinir — `key` ile aynı yol); model değişince
  ayrı anahtar; kişinin anahtarını bozmaz; önbellek boşken aynı anda gelen çağrılar tek üretimin sonucunu paylaşır, hata
  dahil (PPY);
- `phone_key` (TEL K1, ADR-106; harness ve telefon bileti): bileşimin amacı ne olursa olsun `voice-phone`, tek
  asistana bağlı, kimlik `phone:<numara kimliği>`, grupsuz, çağrı anahtarı ömrü; müşteri listesine girmez.
"""
import asyncio
import gc
from uuid import uuid4

import pytest

from hisar_core.crypto import LocalCrypto
from hisar_core.errors import AppError
from hisar_core.ratelimit import RedisRateLimiter
from hisar_core.secretbox import SecretBox
from modules.platform.adapters.call_keys import CallKeysAdapter
from modules.platform.adapters.redis_call_keys import RedisChatKeyStore
from modules.platform.contract import (
    CALL_KEY_TTL_S,
    GUARD_JUDGE_PURPOSE,
    INTERNAL_PURPOSES,
    PHONE_PURPOSE,
    PORTAL_JOB_PURPOSE,
    CallKeys,
)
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
    phone = {await calls.phone_key(t, "takim", "acme", "destek", uuid4()) for _ in range(2)}
    assert len(fresh) == len(tasks) == len(batch) == len(phone) == 2
    assert cached not in fresh | tasks | batch | phone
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


async def test_concurrent_judge_keys_share_one_issue(keys):
    """Uzun metnin pencereleri aynı anda yargılanır (PPY): önbellek boşken her çağrı anahtar üretseydi sonraki,
    öncekinin kullandığı anahtarı LiteLLM'den silerdi."""
    svc, gateway = keys
    t = uuid4()
    issued = await asyncio.gather(*(svc.judge_key(t, "takim", "hisar-qwen") for _ in range(4)))
    assert len(set(issued)) == 1 and len(gateway.model_keys) == 1
    assert gateway.chat_secrets[issued[0]][0] in gateway.keys


def _gated(gateway, monkeypatch):
    """Anahtar üretimi `release` açılana kadar bekler; `errors`'ta hata varsa sıradakiyle düşer. Denemeler sayılır."""
    started, release, create = asyncio.Event(), asyncio.Event(), gateway.create_chat_key
    errors, attempts = [], []

    async def slow(*args, **kwargs):
        attempts.append(1)
        started.set()
        await release.wait()
        if errors:
            raise errors.pop(0)
        return await create(*args, **kwargs)
    monkeypatch.setattr(gateway, "create_chat_key", slow)
    return started, release, errors, attempts


async def _waiting(started: asyncio.Event) -> None:
    await asyncio.wait_for(started.wait(), 5)
    await asyncio.sleep(0.05)                                  # öteki çağrılar da üretimi beklemeye geçsin


async def test_failed_judge_key_issue_is_shared_then_retried(keys, monkeypatch):
    """Üretim düşerse bekleyenler sırayla yeniden denemez: tek deneme, birlikte hata; sonraki çağrı yeniden dener."""
    svc, gateway = keys
    started, release, errors, attempts = _gated(gateway, monkeypatch)
    errors.append(AppError("gateway_unavailable", 502, "x"))
    t = uuid4()
    calls = [asyncio.create_task(svc.judge_key(t, "takim", "hisar-qwen")) for _ in range(8)]
    await _waiting(started)
    release.set()
    results = await asyncio.gather(*calls, return_exceptions=True)
    assert [getattr(r, "code", r) for r in results] == ["gateway_unavailable"] * 8 and len(attempts) == 1
    assert await svc.judge_key(t, "takim", "hisar-qwen") in gateway.chat_secrets and len(attempts) == 2


async def test_cancelled_callers_do_not_break_the_shared_issue(keys, monkeypatch):
    """İlk çağıranın iptali ötekileri ve üretimi düşürmez; bütün bekleyenler iptal olmuşsa üretimin hatası alınmamış
    görev uyarısı bırakmaz."""
    svc, gateway = keys
    started, release, errors, attempts = _gated(gateway, monkeypatch)
    unhandled: list[dict] = []
    loop = asyncio.get_running_loop()
    before = loop.get_exception_handler()
    loop.set_exception_handler(lambda _, context: unhandled.append(context))
    try:
        t = uuid4()
        first, *others = [asyncio.create_task(svc.judge_key(t, "takim", "hisar-qwen")) for _ in range(3)]
        await _waiting(started)
        first.cancel()
        with pytest.raises(asyncio.CancelledError):
            await first
        release.set()
        assert len(set(await asyncio.gather(*others))) == 1 and len(attempts) == 1

        release.clear()
        started.clear()
        errors.append(AppError("gateway_unavailable", 502, "x"))
        alone = asyncio.create_task(svc.judge_key(uuid4(), "takim", "hisar-qwen"))
        await _waiting(started)
        alone.cancel()
        with pytest.raises(asyncio.CancelledError):
            await alone
        release.set()
        await asyncio.sleep(0.05)
        gc.collect()
        assert errors == [] and unhandled == []
    finally:
        loop.set_exception_handler(before)


@pytest.mark.parametrize("composed", [None, PORTAL_JOB_PURPOSE])
async def test_phone_key_is_bound_and_personless_whatever_the_composition(composed):
    gateway = FakeApiKeyGateway()
    extra = {"purpose": composed} if composed else {}
    calls: CallKeys = CallKeysAdapter(gateway, FakeChatKeyStore(), FakeRateLimiter(), **extra)
    t, number = uuid4(), uuid4()
    secret = await calls.phone_key(t, "takim", "acme", "destek", number)
    key_id, groups, ttl = gateway.chat_secrets[secret]
    assert gateway.keys[key_id].purpose == PHONE_PURPOSE and PHONE_PURPOSE in INTERNAL_PURPOSES
    assert (groups, ttl) == ((), CALL_KEY_TTL_S) and gateway.keys[key_id].team_id == "takim"
    assert gateway.phone_meta[secret] == (t, "destek", f"phone:{number}")
    assert "chat_managers" not in vars(gateway)          # kişi / grup / yönetici taşıyan sohbet yolu kullanılmaz
