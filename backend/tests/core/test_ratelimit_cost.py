"""`RedisRateLimiter.hit` maliyeti (KS inceleme madde 12): toplu denetim tek komutla `cost` kadar sayılır; varsayılan
1 aynen (`INCR`)."""
from uuid import uuid4

from hisar_core.ratelimit import RedisRateLimiter


async def test_cost_counts_in_one_hit_and_default_is_one(redis):
    limiter, bucket = RedisRateLimiter(redis, "t:"), f"b-{uuid4()}"
    assert await limiter.hit(bucket, 3, 60) and await limiter.used(bucket) == 1
    assert await limiter.hit(bucket, 3, 60, cost=2) and await limiter.used(bucket) == 3
    assert not await limiter.hit(bucket, 3, 60, cost=2)                              # 5 > 3: reddedilir
    assert 0 < await redis.ttl(f"t:rl:{bucket}") <= 60
