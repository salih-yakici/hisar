"""platform sözleşme sahtesi: `FakeApiKeys` (paket: `tests/contracts/platform/fakes/__init__.py`)."""
from __future__ import annotations

from uuid import UUID

from hisar_core.errors import AppError
from modules.platform.contract import (
    ApiKeyIdentity,
)
from tests.contracts.platform.fakes.tenant_guard import FakeTenantGuard


class FakeApiKeys:
    """`ApiKeys` (`LiteLLMApiKeys`'in anlamı): anahtar → LiteLLM kaydı (takım, meta veri, engel, bütçe / harcama);
    bağ takımla kurulur (meta verideki kurum bir iddiadır), kurum etkin olmalı."""

    def __init__(self, guard: FakeTenantGuard) -> None:
        self.guard, self.keys = guard, {}

    def add(self, key: str, team: str | None, metadata: dict, *, alias: str | None = None, blocked: bool = False,
            max_budget: float | None = None, spend: float = 0.0) -> None:
        self.keys[key] = {"team_id": team, "metadata": metadata, "key_alias": alias, "blocked": blocked,
                          "max_budget": max_budget, "spend": spend}

    async def authenticate(self, key: str) -> ApiKeyIdentity:
        info = self.keys.get(key)
        if info is None:
            raise AppError("invalid_api_key", 401, "API anahtarı geçersiz")
        if info["blocked"]:
            raise AppError("invalid_api_key", 401, "API anahtarı engellenmiş")
        try:
            tenant_id = UUID(str(info["metadata"].get("tenant_id")))
        except ValueError:
            raise AppError("key_not_bound_to_tenant", 403, "Anahtar bir kiracıya bağlı değil") from None
        binding = await self.guard.binding(tenant_id)
        if binding is None or info["team_id"] is None or binding[1] != info["team_id"]:
            raise AppError("key_not_bound_to_tenant", 403, "Anahtar bir kiracıya bağlı değil")
        if binding[0] != "active":
            raise AppError("tenant_not_active", 403, "Kiracı hesabı etkin değil")
        budget = info["max_budget"]
        return ApiKeyIdentity(key, tenant_id, info["team_id"], info["key_alias"], dict(info["metadata"]),
                              budget is not None and info["spend"] >= budget)
