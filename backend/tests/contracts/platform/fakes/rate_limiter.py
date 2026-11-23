"""platform sözleşme sahtesi: `FakeRateLimiter` (paket: `tests/contracts/platform/fakes/__init__.py`)."""
from __future__ import annotations


class FakeRateLimiter:
    def __init__(self) -> None:
        self.counts: dict[str, int] = {}

    async def hit(self, bucket: str, limit: int, window_s: int) -> bool:
        self.counts[bucket] = self.counts.get(bucket, 0) + 1
        return self.counts[bucket] <= limit

    async def used(self, bucket: str) -> int:
        return self.counts.get(bucket, 0)
