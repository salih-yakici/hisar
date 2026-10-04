"""GuardrailGateway'in LiteLLM uygulaması (ADR-019): içerik filtresi + politika + takım bağı.

Kiracı başına adlar `hisar-<tenant_id>` (slug değişse de sabit). Politika bağı takım **adıyla** kurulur
(LiteLLM takım kimliği kabul etmiyor, ölçüldü); ad benzersiz olmadığından bağdan önce doğrulanır.
Hepsi yeniden uygulanabilir: yarım kalan kaydetme bir sonraki kaydetmede tamamlanır.
"""
from __future__ import annotations

from uuid import UUID

import httpx

from hisar_core.errors import AppError

_UNAVAILABLE = ("guardrail_unavailable", 502, "Koruma kuralları model geçidine uygulanamadı; tekrar dene")


def resource_name(tenant_id: UUID) -> str:
    return f"hisar-{tenant_id}"


class LiteLLMGuardrails:
    def __init__(self, client: httpx.AsyncClient, *, base_url: str, master_key: str) -> None:
        self._client, self._base = client, base_url
        self._headers = {"Authorization": f"Bearer {master_key}"}

    async def apply(self, tenant_id: UUID, team_alias: str, params: dict | None) -> None:
        await self._verify_team(tenant_id, team_alias)
        name = resource_name(tenant_id)
        if params is None:
            for a in await self._attachments(name):
                await self._call("DELETE", f"/policies/attachments/{a['attachment_id']}")
            return
        await self._upsert_guardrail(name, params)
        await self._ensure_policy(name)
        if not any(a.get("teams") == [team_alias] for a in await self._attachments(name)):
            await self._call("POST", "/policies/attachments", json={"policy_name": name, "teams": [team_alias]})

    async def _verify_team(self, tenant_id: UUID, alias: str) -> None:
        teams = (await self._call("GET", "/team/list")).json()
        same = [t for t in teams if t.get("team_alias") == alias]
        if len(same) != 1 or (same[0].get("metadata") or {}).get("tenant_id") != str(tenant_id):
            raise AppError("guardrail_conflict", 409,
                           "Kurum takımı model geçidinde doğrulanamadı; destek ekibine bildir")

    async def _upsert_guardrail(self, name: str, params: dict) -> None:
        body = {"guardrail": {"guardrail_name": name, "litellm_params": params, "guardrail_info": {}}}
        listed = (await self._call("GET", "/v2/guardrails/list")).json().get("guardrails") or []
        found = next((g for g in listed if g.get("guardrail_name") == name), None)
        if found:
            await self._call("PUT", f"/guardrails/{found['guardrail_id']}", json=body)
        else:
            await self._call("POST", "/guardrails", json=body)

    async def _ensure_policy(self, name: str) -> None:
        listed = (await self._call("GET", "/policies/list")).json()
        policies = listed.get("policies", []) if isinstance(listed, dict) else listed
        if not any(p.get("policy_name") == name for p in policies):
            await self._call("POST", "/policies", json={"policy_name": name, "guardrails_add": [name],
                                                        "description": "Hisar kurum koruma kuralları (ADR-019)"})

    async def _attachments(self, name: str) -> list[dict]:
        listed = (await self._call("GET", "/policies/attachments/list")).json().get("attachments") or []
        return [a for a in listed if a.get("policy_name") == name]

    async def _call(self, method: str, path: str, **kwargs) -> httpx.Response:
        try:
            r = await self._client.request(method, f"{self._base}{path}", headers=self._headers, **kwargs)
        except httpx.HTTPError:
            raise AppError(*_UNAVAILABLE) from None
        if r.status_code != 200:
            raise AppError(*_UNAVAILABLE)
        return r
