"""platform sözleşme sahtesi: `FakeIdempotency` (paket: `tests/contracts/platform/fakes/__init__.py`)."""
from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from hisar_core.errors import AppError

if TYPE_CHECKING:
    from tests.contracts.world import FakeWorld


class FakeIdempotency:
    """`Idempotency` (Postgres: `idempotency_keys`): `world.idempotency_expired` süresi (24 sa) dolmuş sayılan
    anahtarlar — ayırmada yokmuş gibi, `purge_expired` siler."""

    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id
        self._expired: set = world.__dict__.setdefault("idempotency_expired", set())

    async def reserve(self, scope: str, key: str, request_hash: str) -> dict | None:
        if (self._t, scope, key) in self._expired:
            self._expired.discard((self._t, scope, key))
            self._w.idempotency.pop((self._t, scope, key), None)
        found = self._w.idempotency.get((self._t, scope, key))
        if found is None:
            self._w.idempotency[(self._t, scope, key)] = (request_hash, None)
            return None
        if found[0] != request_hash:
            raise AppError("idempotency_key_reused", 422, "x")
        if found[1] is None:
            raise AppError("idempotency_in_progress", 409, "x")
        return found[1]

    async def complete(self, scope: str, key: str, response: dict) -> None:
        h, _ = self._w.idempotency[(self._t, scope, key)]
        self._w.idempotency[(self._t, scope, key)] = (h, response)

    async def release(self, scope: str, key: str) -> None:
        if self._w.idempotency.get((self._t, scope, key), ("", {}))[1] is None:
            self._w.idempotency.pop((self._t, scope, key), None)

    async def purge_expired(self) -> int:
        mine = [k for k in self._expired if k[0] == self._t]
        for k in mine:
            self._expired.discard(k)
            self._w.idempotency.pop(k, None)
        return len(mine)
