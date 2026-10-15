"""Platform Redis'i ACL'i (security Z6): portal-api yalnızca kendi anahtarlarına erişir."""
import pytest
from redis.asyncio import Redis
from redis.exceptions import AuthenticationError, ConnectionError, NoPermissionError, ResponseError

from apps.portal_api.config import get_portal_settings

pytestmark = pytest.mark.live


@pytest.fixture
async def portal_redis():
    r = Redis.from_url(get_portal_settings().redis_url, decode_responses=True)
    try:
        await r.ping()
    except ConnectionError:
        pytest.skip("Redis çalışmıyor (make up)")
    yield r
    await r.aclose()


async def test_anonymous_access_denied():
    url = get_portal_settings().redis_url
    anon = Redis.from_url("redis://" + url.split("@", 1)[1])
    with pytest.raises((AuthenticationError, ResponseError)):
        await anon.get("sess:x")
    await anon.aclose()


async def test_portal_limited_to_own_prefixes(portal_redis):
    await portal_redis.set("sess:acl-probe", "1", ex=5)
    assert await portal_redis.get("sess:acl-probe") == "1"
    # Kuyruk Redis'te değil (DBOS, H17): arq:* artık portal'da da kapalı
    for key in ("arq:x", "bull:x", "langfuse:x", "ingest:x", "hisar:x"):
        with pytest.raises(NoPermissionError):
            await portal_redis.get(key)


@pytest.mark.parametrize("cmd", [("KEYS", "*"), ("FLUSHALL",), ("CONFIG", "GET", "*"), ("ACL", "LIST"),
                                 ("SCAN", "0"), ("RANDOMKEY",), ("SELECT", "1"), ("DUMP", "sess:x"),
                                 ("MOVE", "sess:x", "1"), ("EVAL", "return 1", "0"), ("DBSIZE",), ("ZCARD", "sess:x")])
async def test_portal_cannot_run_dangerous_commands(portal_redis, cmd):
    with pytest.raises(NoPermissionError):
        await portal_redis.execute_command(*cmd)
