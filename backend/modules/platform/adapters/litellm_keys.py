"""`ApiKeys`'in LiteLLM uygulaması (ADR-009): anahtar LiteLLM'e kendisiyle sorulur (kendi doğrulama mantığımız yok);
`metadata.tenant_id` değiştirilebilir bir iddiadır, bağ LiteLLM takımıyla kurulur (Z9). Master key okunmaz.
agent-service (asistan API'si) ve rag-service (genel RAG API'si, M2) ortak kullanır."""
from __future__ import annotations

from uuid import UUID

import httpx

from hisar_core.errors import AppError
from modules.platform.contract import ApiKeyIdentity, TenantGuard

_UNAVAILABLE = ("gateway_unavailable", 502, "Model gateway'i yanıt vermiyor")
_INVALID = ("invalid_api_key", 401, "API anahtarı geçersiz")
_UNBOUND = ("key_not_bound_to_tenant", 403, "Anahtar bir kiracıya bağlı değil")


class LiteLLMApiKeys:
    def __init__(self, http: httpx.AsyncClient, guard: TenantGuard) -> None:
        self._http, self._guard = http, guard

    async def authenticate(self, key: str) -> ApiKeyIdentity:
        try:
            r = await self._http.get("/key/info", headers={"Authorization": f"Bearer {key}"})
        except httpx.HTTPError as exc:
            raise AppError(*_UNAVAILABLE) from exc
        if r.status_code in (401, 403, 404):
            raise AppError(*_INVALID)
        if r.status_code != 200:  # noqa: PLR2004 DZ2 taban (ADR-094)
            raise AppError(*_UNAVAILABLE)
        info = r.json().get("info") or {}
        if info.get("blocked"):
            raise AppError("invalid_api_key", 401, "API anahtarı engellenmiş")
        metadata = info.get("metadata") or {}
        try:
            tenant_id = UUID(str(metadata.get("tenant_id")))
        except ValueError:
            raise AppError(*_UNBOUND) from None
        team_id = info.get("team_id")
        binding = await self._guard.binding(tenant_id)
        if binding is None or team_id is None or binding[1] != team_id:
            raise AppError(*_UNBOUND)
        if binding[0] != "active":
            raise AppError("tenant_not_active", 403, "Kiracı hesabı etkin değil")
        budget, spend = info.get("max_budget"), info.get("spend") or 0
        exhausted = isinstance(budget, int | float) and isinstance(spend, int | float) and spend >= budget
        return ApiKeyIdentity(key, tenant_id, team_id, info.get("key_alias"), dict(metadata), exhausted)
