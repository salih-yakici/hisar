"""TeamAdmin'in LiteLLM uygulaması — master key yalnızca portal-api'de (05-litellm-gateway kural 3)."""
from uuid import UUID

import httpx

from hisar_core.errors import AppError

_UNAVAILABLE = ("gateway_unavailable", 502, "Model gateway'ine ulaşılamıyor")


class LiteLLMAdmin:
    def __init__(self, client: httpx.AsyncClient, *, base_url: str, master_key: str) -> None:
        self._client, self._base = client, base_url
        self._headers = {"Authorization": f"Bearer {master_key}"}

    async def ensure_team(self, tenant_id: UUID, slug: str) -> str:
        """LiteLLM takım adını benzersiz tutmaz (ölçüldü): metadata.tenant_id ile aranır."""
        existing = await self._find_team(tenant_id)
        if existing:
            return existing
        r = await self._request("POST", "/team/new",
                                json={"team_alias": slug, "metadata": {"tenant_id": str(tenant_id)}})
        if r.status_code != 200:
            raise AppError(*_UNAVAILABLE)
        return r.json()["team_id"]

    async def _find_team(self, tenant_id: UUID) -> str | None:
        r = await self._request("GET", "/team/list")
        if r.status_code != 200:
            raise AppError(*_UNAVAILABLE)
        return next((t["team_id"] for t in r.json()
                     if (t.get("metadata") or {}).get("tenant_id") == str(tenant_id)), None)

    async def _request(self, method: str, path: str, **kwargs) -> httpx.Response:
        try:
            return await self._client.request(method, f"{self._base}{path}", headers=self._headers, **kwargs)
        except httpx.HTTPError as exc:
            raise AppError(*_UNAVAILABLE) from exc
