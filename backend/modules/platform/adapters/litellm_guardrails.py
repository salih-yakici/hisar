"""GuardrailGateway'in LiteLLM uygulaması (ADR-019): koruyucu + politika + takım bağı, koruyucu başına.

Kiracı başına adlar `hisar-<tenant_id>` + ek (içerik filtresi "", sağlama "-sagla"); slug değişse de sabit.
Her koruyucunun kendi politikası ve bağı var: LiteLLM'de yayındaki politika değiştirilemiyor (yalnızca
taslak sürüm), koruyucu eklemek için politika sürümü yönetmek yerine ayrı politika bağlanır. Politika bağı takım
**adıyla** kurulur
(LiteLLM takım kimliği kabul etmiyor, ölçüldü); ad benzersiz olmadığından bağdan önce doğrulanır.
Hepsi yeniden uygulanabilir: yarım kalan kaydetme bir sonraki kaydetmede tamamlanır.

KR (2026-10-16): LiteLLM her koruyucuyu bir geri çağrı olarak kaydeder ve sınır (`LITELLM_MAX_CALLBACKS`) dolunca
yenisini belleğe **yüklemez**; politika "uygulandı" der, istek korumasız geçer. Bu yüzden kaydetme koruyucunun
yüklendiğini deneme ucuyla doğrular (`missing`), bağı kalkan koruyucu politikasıyla birlikte silinir (geri çağrı
serbest kalır) ve uzlaştırıcı (`GuardrailReconciler`) etkin olmayan kurumların koruyucularını kaldırır.
"""
from __future__ import annotations

from http import HTTPStatus
from typing import Any
from uuid import UUID

import httpx

from hisar_core.errors import AppError
from modules.platform.contract import GuardrailParams

_UNAVAILABLE = ("guardrail_unavailable", 502, "Koruma kuralları model geçidine uygulanamadı; tekrar dene")
_NOT_LOADED = ("guardrail_not_loaded", 502, "Koruma kuralları model geçidinde etkinleşmedi; destek ekibine bildir")
_PREFIX = "hisar-"


def resource_name(tenant_id: UUID) -> str:
    return f"hisar-{tenant_id}"


class LiteLLMGuardrails:
    def __init__(self, client: httpx.AsyncClient, *, base_url: str, master_key: str) -> None:
        self._client, self._base = client, base_url
        self._headers = {"Authorization": f"Bearer {master_key}"}

    async def apply(self, tenant_id: UUID, team_alias: str, guardrails: dict[str, GuardrailParams | None]) -> None:
        await self._verify_team(tenant_id, team_alias)
        for suffix, params in guardrails.items():
            name = resource_name(tenant_id) + suffix
            if params is None:
                await self._drop(name)
                continue
            await self._upsert_guardrail(name, params)
            await self._ensure_policy(name)
            if not any(a.get("teams") == [team_alias] for a in await self._attachments(name)):
                await self._call("POST", "/policies/attachments", json={"policy_name": name, "teams": [team_alias]})
        if await self.missing(tenant_id, [s for s, params in guardrails.items() if params is not None]):
            raise AppError(*_NOT_LOADED)

    async def tenants(self) -> set[UUID]:
        """Geçitte koruyucusu olan kiracılar (veritabanındaki kayıtlar; bellekte olmasalar da)."""
        out: set[UUID] = set()
        for g in await self._guardrails():
            name = g.get("guardrail_name") or ""
            if name.startswith(_PREFIX):
                try:
                    out.add(UUID(name[len(_PREFIX):len(_PREFIX) + 36]))
                except ValueError:
                    continue
        return out

    async def missing(self, tenant_id: UUID, suffixes: list[str]) -> list[str]:
        """Bellekte yüklü olmayan koruyucuların ekleri: deneme ucu yüklü olmayana 404 döner (içerik içermeyen
        tek karakterle sorulur; hiçbir kurala takılmaz)."""
        out: list[str] = []
        for suffix in suffixes:
            body = {"guardrail_name": resource_name(tenant_id) + suffix, "text": "."}
            try:
                r = await self._client.post(f"{self._base}/guardrails/apply_guardrail", headers=self._headers,
                                            json=body)
            except httpx.HTTPError:
                raise AppError(*_UNAVAILABLE) from None
            if r.status_code == HTTPStatus.NOT_FOUND:
                out.append(suffix)
            elif r.status_code != HTTPStatus.OK:
                raise AppError(*_UNAVAILABLE)
        return out

    async def remove(self, tenant_id: UUID) -> None:
        """Kiracının bütün koruyucuları, politikaları ve bağları (ad önekiyle; ileride eklenecek ekler dahil)."""
        prefix = resource_name(tenant_id)
        names = {g.get("guardrail_name") for g in await self._guardrails()}
        for name in sorted(n for n in names if n and n.startswith(prefix)):
            await self._drop(name)

    async def _drop(self, name: str) -> None:
        """Bağ, politika (bütün sürümleri) ve koruyucu; koruyucunun silinmesi geri çağrıyı bellekten de çıkarır."""
        for a in await self._attachments(name):
            await self._call("DELETE", f"/policies/attachments/{a['attachment_id']}")
        policies = await self._policies()
        if any(p.get("policy_name") == name for p in policies):
            await self._call("DELETE", f"/policies/name/{name}/all-versions")
        for g in await self._guardrails():
            if g.get("guardrail_name") == name:
                await self._call("DELETE", f"/guardrails/{g['guardrail_id']}")

    async def _guardrails(self) -> list[dict[str, Any]]:
        listed = (await self._call("GET", "/v2/guardrails/list")).json()
        guardrails: list[dict[str, Any]] = listed.get("guardrails") or []
        return guardrails

    async def _verify_team(self, tenant_id: UUID, alias: str) -> None:
        teams: list[dict[str, Any]] = (await self._call("GET", "/team/list")).json()
        same = [t for t in teams if t.get("team_alias") == alias]
        metadata: dict[str, Any] = (same[0].get("metadata") or {}) if len(same) == 1 else {}
        if len(same) != 1 or metadata.get("tenant_id") != str(tenant_id):
            raise AppError("guardrail_conflict", 409,
                           "Kurum takımı model geçidinde doğrulanamadı; destek ekibine bildir")

    async def _upsert_guardrail(self, name: str, params: GuardrailParams) -> None:
        body: dict[str, object] = {"guardrail": {"guardrail_name": name, "litellm_params": params,
                                                 "guardrail_info": {}}}
        found = next((g for g in await self._guardrails() if g.get("guardrail_name") == name), None)
        if found:
            await self._call("PUT", f"/guardrails/{found['guardrail_id']}", json=body)
        else:
            await self._call("POST", "/guardrails", json=body)

    async def _ensure_policy(self, name: str) -> None:
        policies = await self._policies()
        if not any(p.get("policy_name") == name for p in policies):
            await self._call("POST", "/policies", json={"policy_name": name, "guardrails_add": [name],
                                                        "description": "Hisar kurum koruma kuralları (ADR-019)"})

    async def _policies(self) -> list[dict[str, Any]]:
        listed: dict[str, Any] | list[dict[str, Any]] = (await self._call("GET", "/policies/list")).json()
        return listed.get("policies", []) if isinstance(listed, dict) else listed

    async def _attachments(self, name: str) -> list[dict[str, Any]]:
        body = (await self._call("GET", "/policies/attachments/list")).json()
        listed: list[dict[str, Any]] = body.get("attachments") or []
        return [a for a in listed if a.get("policy_name") == name]

    async def _call(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        try:
            r = await self._client.request(method, f"{self._base}{path}", headers=self._headers, **kwargs)
        except httpx.HTTPError:
            raise AppError(*_UNAVAILABLE) from None
        if r.status_code != HTTPStatus.OK:
            raise AppError(*_UNAVAILABLE)
        return r
