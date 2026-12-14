"""Yönlendirme belleği ve yargıç anahtarı kaydı (KYR adım 9): gerçek Redis'te gidiş-dönüş, ömür, silme; değerde metin
yok (yalnızca konu kimlikleri / varlık); anahtarlar guard'ın ACL alanında (`guard:*`) ve adaptör yalnızca compose'daki
guard ACL'sinin izin verdiği komutları kullanır (security şartı: EXISTS izinsiz)."""
import re
import shlex
from uuid import uuid4

import pytest
from redis.asyncio import Redis
from redis.exceptions import NoPermissionError

from hisar_core.config import INFRA_DIR
from modules.guard.adapters.redis_redirect_memory import (
    JUDGE_KEY_PREFIX,
    REDIRECT_PREFIX,
    REDIRECT_TTL_S,
    RedisJudgeKeyMarks,
    RedisRedirectMemory,
)
from modules.platform.contract import CALL_KEY_TTL_S


def guard_acl_rules() -> list[str]:
    """`infra/compose.yml`'deki `--user guard …` satırının kuralları (parola hariç), compose'daki gibi."""
    text = (INFRA_DIR / "compose.yml").read_text()
    m = re.search(r"--user guard on \S+ (.+?)\n\s*(-@all[^\n]*)", text)
    assert m is not None, "compose.yml'de guard Redis kullanıcısı bulunamadı"
    return [*shlex.split(m.group(1)), *shlex.split(m.group(2))]


@pytest.fixture
async def guard_redis(redis, redis_url):
    """compose'daki guard ACL'siyle açılmış kullanıcı (yönetici bağlantısı kurar, adaptör guard kullanıcısıyla koşar)."""
    user, password = f"guard-{uuid4().hex[:8]}", uuid4().hex
    await redis.execute_command("ACL", "SETUSER", user, "on", f">{password}", *guard_acl_rules())
    client = Redis.from_url(redis_url, username=user, password=password)
    yield client
    await client.aclose()
    await redis.execute_command("ACL", "DELUSER", user)


async def test_redirect_memory_round_trip_ttl_and_forget(redis):
    memory, key = RedisRedirectMemory(redis), f"t:{uuid4()}:p:sys:text"
    assert await memory.recall(key) == ()
    await memory.remember(key, ["hitap", "maas"])
    assert await memory.recall(key) == ("hitap", "maas")
    assert 0 < await redis.ttl(REDIRECT_PREFIX + key) <= REDIRECT_TTL_S
    assert (await redis.get(REDIRECT_PREFIX + key)) in (b'["hitap", "maas"]', '["hitap", "maas"]')
    await memory.forget(key)
    assert await memory.recall(key) == () and not await redis.exists(REDIRECT_PREFIX + key)
    await redis.set(REDIRECT_PREFIX + key, "bozuk{")
    assert await memory.recall(key) == ()                                 # bozuk değer ıska (talimat eklenmez)


async def test_judge_key_marks_round_trip(redis):
    marks, digest = RedisJudgeKeyMarks(redis), uuid4().hex
    assert not await marks.marked(digest)
    await marks.mark(digest)
    assert await marks.marked(digest)
    assert 0 < await redis.ttl(JUDGE_KEY_PREFIX + digest) <= CALL_KEY_TTL_S
    assert REDIRECT_PREFIX.startswith("guard:") and JUDGE_KEY_PREFIX.startswith("guard:")


async def test_adapters_run_with_only_the_guard_acl_commands(guard_redis):
    assert "+exists" not in guard_acl_rules()                             # şartın kaynağı: EXISTS izinsiz
    with pytest.raises(NoPermissionError):
        await guard_redis.exists(JUDGE_KEY_PREFIX + "x")                  # kurgunun gerçekten kısıtladığı sabit
    memory, marks, key, digest = RedisRedirectMemory(guard_redis), RedisJudgeKeyMarks(guard_redis), f"t:{uuid4()}", uuid4().hex
    await memory.remember(key, ["hitap"])
    assert await memory.recall(key) == ("hitap",)
    await memory.forget(key)
    assert await memory.recall(key) == ()
    assert not await marks.marked(digest)
    await marks.mark(digest)
    assert await marks.marked(digest)
