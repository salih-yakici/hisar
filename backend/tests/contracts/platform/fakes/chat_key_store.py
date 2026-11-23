"""platform sözleşme sahtesi: `FakeChatKeyStore` (paket: `tests/contracts/platform/fakes/__init__.py`)."""
from __future__ import annotations


class FakeChatKeyStore:
    def __init__(self) -> None:
        self.secrets: dict[tuple, str] = {}
        self.ids: dict[tuple, str] = {}

    async def get(self, tenant_id, subject, groups):
        return self.secrets.get((tenant_id, subject, tuple(sorted(groups))))

    async def put(self, tenant_id, subject, groups, key_id, secret, ttl_s):
        k = (tenant_id, subject, tuple(sorted(groups)))
        previous = self.ids.get(k)
        self.secrets[k], self.ids[k] = secret, key_id
        return previous

    async def drop(self, tenant_id, subject, groups):
        self.secrets.pop((tenant_id, subject, tuple(sorted(groups))), None)
