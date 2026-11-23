"""Redis istemcisi bağlantı adresinden (redis-py `Redis.from_url`): süreçlerin tek kurulum noktası.

redis-py'nin `from_url(**kwargs)` imzası tipsiz (pyright strict: kısmen bilinmez); tipli sınır burada (DZ4 adım 11).
"""
from __future__ import annotations

from typing import Any, Protocol, cast

from redis.asyncio import Redis


class _FromUrl(Protocol):
    def from_url(self, url: str, **kwargs: Any) -> Redis: ...


def redis_from_url(url: str, *, decode_responses: bool = False) -> Redis:
    # cast: dış kütüphane Unknown sınırı (redis-py `from_url` **kwargs tip açıklamasız); davranış aynı çağrı
    return cast(_FromUrl, Redis).from_url(url, decode_responses=decode_responses)
