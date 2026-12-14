"""Eski kurum koruyucularının tek seferlik temizliği (KS adım 21, `make guardrails-sync`; ops CLI, ana anahtarla).

KS'den önce her kurumun LiteLLM'de kendi koruyucusu vardı: `hisar-<tenant_id>` (içerik filtresi) ve
`hisar-<tenant_id>-sagla` (sağlama), her biri aynı adlı politika ve kurum takımına bağıyla (ADR-019, KR). KS'de koruma
ortak `hisar-koruma` / `hisar-koruma-anlam` koruyucularına ve Koruma Servisi profillerine geçti; eski kaynaklar bu
komutla silinir. Yalnızca bu ad biçimi silinir (ortak koruyucular ve başka adlar dokunulmaz). Yeniden uygulanabilir:
silinecek kaynak kalmadıysa hiçbir şey yapmaz. Sıra: bağ → politika (bütün sürümleri) → koruyucu (geri çağrı
bellekten de çıkar).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from http import HTTPStatus
from typing import Any

import httpx

from hisar_core.errors import AppError, Shared

LEGACY_NAME = re.compile(r"^hisar-[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}(-sagla)?$")


@dataclass(frozen=True)
class LiteLLMCleanupCounts:
    attachments: int
    policies: int
    guardrails: int


class LiteLLMGuardrailCleanup:
    def __init__(self, client: httpx.AsyncClient, *, base_url: str, master_key: str) -> None:
        self._client, self._base = client, base_url
        self._headers = {"Authorization": f"Bearer {master_key}"}

    async def run(self) -> LiteLLMCleanupCounts:
        attachments = [a for a in await self._list("/policies/attachments/list", "attachments")
                       if _legacy(a.get("policy_name"))]
        for a in attachments:
            await self._call("DELETE", f"/policies/attachments/{a['attachment_id']}")
        policies = sorted({p["policy_name"] for p in await self._list("/policies/list", "policies")
                           if _legacy(p.get("policy_name"))})
        for name in policies:
            await self._call("DELETE", f"/policies/name/{name}/all-versions")
        guardrails = [g for g in await self._list("/v2/guardrails/list", "guardrails")
                      if _legacy(g.get("guardrail_name"))]
        for g in guardrails:
            await self._call("DELETE", f"/guardrails/{g['guardrail_id']}")
        return LiteLLMCleanupCounts(len(attachments), len(policies), len(guardrails))

    async def _list(self, path: str, key: str) -> list[dict[str, Any]]:
        body: dict[str, Any] | list[dict[str, Any]] = (await self._call("GET", path)).json()
        if isinstance(body, list):
            return body
        listed: list[dict[str, Any]] = body.get(key) or []
        return listed

    async def _call(self, method: str, path: str) -> httpx.Response:
        try:
            r = await self._client.request(method, f"{self._base}{path}", headers=self._headers)
        except httpx.HTTPError:
            raise AppError.shared(Shared.GATEWAY_UNAVAILABLE) from None
        if r.status_code != HTTPStatus.OK:
            raise AppError.shared(Shared.GATEWAY_UNAVAILABLE, f"Model geçidi {method} {path}: {r.status_code}")
        return r


def _legacy(name: object) -> bool:
    return isinstance(name, str) and LEGACY_NAME.match(name) is not None
