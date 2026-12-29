"""platform sözleşme sahtesi: `FakeTenantLogos` (paket: `tests/contracts/platform/fakes/__init__.py`)."""
from __future__ import annotations


class FakeTenantLogos:
    """Kurum logosu (IKK): kurum → (WebP, sha256)."""

    def __init__(self, world, tenant_id) -> None:
        self._logos, self._t = world.__dict__.setdefault("logos", {}), tenant_id

    async def version(self):
        found = self._logos.get(self._t)
        return found[1][:12] if found else None

    async def get(self):
        return self._logos.get(self._t)

    async def save(self, image, sha256):
        self._logos[self._t] = (image, sha256)

    async def delete(self):
        return self._logos.pop(self._t, None) is not None
