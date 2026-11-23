"""LiteLLM yönetimi — master key yalnızca portal-api'de (05-litellm-gateway kural 3).

TeamAdmin (operatör: takım kurma, askıya alma) ve ApiKeyGateway (web: anahtarlar).
"""
import secrets
from datetime import datetime
from uuid import UUID

import httpx

from hisar_core.errors import AppError, Shared
from modules.inference.contract import ModelCatalog
from modules.platform.contract import EMBED_PURPOSE, PORTAL_CHAT_PURPOSE, TASK_PURPOSE
from modules.platform.domain.api_key import ApiKey, VerifiedKey
from modules.platform.domain.billing import BUDGET_DURATION

_PAGE = 100


def _key(d: dict) -> ApiKey:
    alias = d.get("key_alias") or ""
    created = d.get("created_at")
    return ApiKey(
        id=d.get("token") or d.get("token_id"),
        team_id=d.get("team_id"),
        name=alias.split("/", 1)[1] if "/" in alias else alias,   # LiteLLM'de "<slug>/<ad>"
        masked=d.get("key_name") or "",
        max_budget=d.get("max_budget"),
        rpm_limit=d.get("rpm_limit"),
        spend=float(d.get("spend") or 0.0),
        blocked=bool(d.get("blocked")),
        created_at=datetime.fromisoformat(created.replace("Z", "+00:00")) if created else None,
        purpose=(d.get("metadata") or {}).get("purpose"),
    )


SYSTEM_INGEST_ALIAS = "system/ingest"

class LiteLLMAdmin:
    def __init__(self, client: httpx.AsyncClient, *, base_url: str, master_key: str,
                 models: ModelCatalog | None = None) -> None:
        """`models` verilirse kurum takımları yalnızca müşteriye açık modelleri çağırabilir (ADR-026);
        koruma ve yeniden sıralama modelleri takıma verilmez."""
        self._client, self._base = client, base_url
        self._headers = {"Authorization": f"Bearer {master_key}"}
        self._models = models

    async def ensure_team(self, tenant_id: UUID, slug: str) -> str:
        """LiteLLM takım adını benzersiz tutmaz (ölçüldü): metadata.tenant_id ile aranır."""
        existing = await self._find_team(tenant_id)
        if existing:
            return existing
        body: dict = {"team_alias": slug, "metadata": {"tenant_id": str(tenant_id)}}
        if self._models:
            body["models"] = self._models.customer_names()
        r = await self._request("POST", "/team/new", json=body)
        if r.status_code != 200:  # noqa: PLR2004 DZ2 taban (ADR-094)
            raise AppError.shared(Shared.GATEWAY_UNAVAILABLE)
        return r.json()["team_id"]

    def _embedding_name(self) -> str:
        if not self._models:
            raise RuntimeError("model kataloğu verilmedi (LiteLLMAdmin(models=...))")
        return self._models.name("embedding")

    async def sync_models(self) -> tuple[int, bool]:
        """models.toml değişince (ad, önek, model): kurum takımlarının model izni ve sistem indeksleme
        anahtarının modeli yeni adlara çekilir; zaten doğru olan takım yeniden yazılmaz. Yeniden uygulanabilir.
        Döner: (güncellenen takım, anahtar var mı)."""
        names = self._models.customer_names() if self._models else None
        if names is None:
            raise RuntimeError("model kataloğu verilmedi (LiteLLMAdmin(models=...))")
        r = await self._request("GET", "/team/list")
        await self._ok(r)
        teams = [t for t in r.json() if (t.get("metadata") or {}).get("tenant_id")
                 and sorted(t.get("models") or []) != sorted(names)]          # yalnızca farklı olanlar (5 dk iş)
        for t in teams:
            await self._ok(await self._request("POST", "/team/update", json={"team_id": t["team_id"], "models": names}))
        r = await self._request("GET", "/key/list", params={"key_alias": SYSTEM_INGEST_ALIAS,
                                                            "return_full_object": "true"})
        await self._ok(r)
        keys = [k for k in r.json().get("keys") or []
                if isinstance(k, dict) and k.get("key_alias") == SYSTEM_INGEST_ALIAS]
        for k in (k for k in keys if (k.get("models") or []) != [self._embedding_name()]):
            await self._ok(await self._request("POST", "/key/update",
                                               json={"key": k["token"], "models": [self._embedding_name()]}))
        return len(teams), bool(keys)

    async def _find_team(self, tenant_id: UUID) -> str | None:
        r = await self._request("GET", "/team/list")
        if r.status_code != 200:  # noqa: PLR2004 DZ2 taban (ADR-094)
            raise AppError.shared(Shared.GATEWAY_UNAVAILABLE)
        return next((t["team_id"] for t in r.json()
                     if (t.get("metadata") or {}).get("tenant_id") == str(tenant_id)), None)

    async def _request(self, method: str, path: str, **kwargs) -> httpx.Response:
        try:
            return await self._client.request(method, f"{self._base}{path}", headers=self._headers, **kwargs)
        except httpx.HTTPError as exc:
            raise AppError.shared(Shared.GATEWAY_UNAVAILABLE) from exc

    # --- askıya alma (security Z8): key/block anında etkili, team/block ~45 sn (ölçüldü) ---

    async def suspend_team(self, team_id: str) -> int:
        keys = await self.list_keys(team_id)
        for k in keys:
            await self._ok(await self._request("POST", "/key/block", json={"key": k.id}))
        await self._ok(await self._request("POST", "/team/block", json={"team_id": team_id}))
        return len(keys)

    async def reactivate_team(self, team_id: str) -> int:
        await self._ok(await self._request("POST", "/team/unblock", json={"team_id": team_id}))
        keys = await self.list_keys(team_id)
        for k in keys:
            await self._ok(await self._request("POST", "/key/unblock", json={"key": k.id}))
        return len(keys)

    # --- kurum bütçesi (ADR-030): LİSTE biriminde, takvim ayı ---

    async def set_team_budget(self, team_id: str, max_budget: float | None) -> None:
        """None = sınırsız. Takım harcaması kurumun tüm anahtarlarını (portal sohbeti, gömme, yargıç) kapsar."""
        await self._ok(await self._request("POST", "/team/update", json={
            "team_id": team_id, "max_budget": max_budget, "budget_duration": BUDGET_DURATION}))

    async def set_team_rate(self, team_id: str, tpm: int, rpm: int) -> None:
        """Takım hızı (Y12): kurumun tüm anahtarlarının toplamı; 0 = sınırsız (LiteLLM'de null)."""
        await self._ok(await self._request("POST", "/team/update", json={
            "team_id": team_id, "tpm_limit": tpm or None, "rpm_limit": rpm or None}))

    async def team_spend(self, team_id: str) -> float:
        """Bu dönemin (takvim ayı) takım harcaması, liste biriminde; bütçe ayın 1'inde sıfırlanınca sıfırlanır."""
        r = await self._request("GET", "/team/info", params={"team_id": team_id})
        await self._ok(r)
        info = r.json().get("team_info") or {}
        return float(info.get("spend") or 0.0)

    # --- ApiKeyGateway ---

    async def list_keys(self, team_id: str) -> list[ApiKey]:
        """Tüm sayfalar (security Y2): askıya alma bu listeyle engeller, eksik sayfa = anında
        durmayan anahtar."""
        keys, page = [], 1
        while True:
            r = await self._request("GET", "/key/list", params={
                "team_id": team_id, "return_full_object": "true", "size": _PAGE, "page": page})
            await self._ok(r)
            body = r.json()
            keys += [_key(k) for k in body.get("keys", []) if k.get("team_id") == team_id]
            if page >= int(body.get("total_pages") or 1) or not body.get("keys"):
                return keys
            page += 1

    async def get_key(self, key_id: str) -> ApiKey | None:
        r = await self._request("GET", "/key/info", params={"key": key_id})
        if r.status_code in (400, 404):
            return None
        await self._ok(r)
        info = r.json().get("info") or {}
        return _key({**info, "token": key_id})

    async def create_system_ingest_key(self) -> str:
        """sk-system-ingest (ADR-009 istisnası, docs/05): yalnızca embedding modeli, takımsız.
        Aynı takma adla anahtar varsa üretmez (döndürmek = eskisini silip yeniden üretmek)."""
        r = await self._request("POST", "/key/generate", json={
            "key_alias": SYSTEM_INGEST_ALIAS, "models": [self._embedding_name()],
            "metadata": {"purpose": "system-ingest"},
        })
        if r.status_code == 400 and "already exists" in r.text:  # noqa: PLR2004 DZ2 taban (ADR-094)
            raise AppError("key_name_taken", 409, f"{SYSTEM_INGEST_ALIAS} zaten var; döndürmek için önce eskisini sil")
        await self._ok(r)
        return r.json()["key"]

    async def create_key(self, team_id: str, tenant_id: UUID, slug: str, name: str,
                         max_budget: float | None, rpm_limit: int | None) -> tuple[ApiKey, str]:
        r = await self._request("POST", "/key/generate", json={
            "team_id": team_id, "key_alias": f"{slug}/{name}",
            "max_budget": max_budget, "rpm_limit": rpm_limit,
            "metadata": {"tenant_id": str(tenant_id)},      # yalnızca raporlama; bağ team_id (Z9)
        })
        if r.status_code == 400 and "already exists" in r.text:  # noqa: PLR2004 DZ2 taban (ADR-094)
            raise AppError("key_name_taken", 409, "Bu adla bir anahtar zaten var")
        await self._ok(r)
        body = r.json()
        return _key(body), body["key"]

    async def create_chat_key(self, team_id: str, tenant_id: UUID, slug: str, groups: tuple[str, ...],
                              ttl_s: int, user: str | None = None, manager: bool = False,  # noqa: FBT001, FBT002 DZ2 taban (ADR-094)
                              task_id: UUID | None = None, task_level: int = 0, tpm_limit: int = 0,
                              max_budget: float | None = None,
                              purpose: str = PORTAL_CHAT_PURPOSE) -> tuple[str, str]:
        """Portal "Asistana sor" anahtarı: kiracı takımında (harcama kiracıya, ADR-009), kısa ömürlü,
        kullanıcının grupları ve kimliği metadata'da (agent-service yalnızca bunu güvenilir kaynak sayar;
        kimlik onaylı yazmada işlemi öneren kişiyi bağlar, ADR-040). `user_id` aynı kimlik: geçit kullanıcı başına
        MCP belirtecini buna bağlar (ADR-072; takım üyeliği ve LiteLLM kullanıcı kaydı gerekmez, KK0)."""
        purpose = TASK_PURPOSE if task_id else purpose
        meta = {"tenant_id": str(tenant_id), "purpose": purpose,
                "user_groups": list(groups)}
        if task_id:                     # OT O1: görev anahtarı — harness yazma araçlarını vermez (kanal task)
            meta["task_id"] = str(task_id)
            meta["task_level"] = task_level         # OT: 0 yazmasız · 1 kuru · 2 onaylı · 3 kurala uyan · 4 hepsi
        if user:
            meta["user"] = user
        if manager:                     # AY: gruba kısıtlı asistan yöneticiye açık
            meta["manager"] = True
        body = {"team_id": team_id, "duration": f"{ttl_s}s",
                "key_alias": f"{slug}/{'task' if task_id else 'portal-sohbet'}-{secrets.token_hex(4)}",
                "metadata": meta}
        if user:
            body["user_id"] = user
        if tpm_limit:                   # OT O4: görev bütçesi LiteLLM'in kendi sınırlarıyla (aşımda istek reddedilir)
            body["tpm_limit"] = tpm_limit
        if max_budget:
            body["max_budget"] = max_budget
        r = await self._request("POST", "/key/generate", json=body)
        await self._ok(r)
        body = r.json()
        return body.get("token") or body.get("token_id") or "", body["key"]

    async def verify_secret(self, secret: str) -> VerifiedKey | None:
        r = await self._request("GET", "/key/info", params={"key": secret})
        if r.status_code in (400, 401, 403, 404):
            return None
        await self._ok(r)
        info = r.json().get("info") or {}
        meta = info.get("metadata") or {}
        return VerifiedKey(tenant_id=str(meta["tenant_id"]) if meta.get("tenant_id") else None,
                           team_id=info.get("team_id"), blocked=bool(info.get("blocked")),
                           purpose=meta.get("purpose"))

    async def create_embed_key(self, team_id: str, tenant_id: UUID, slug: str, assistant_slug: str,
                               groups: tuple[str, ...], restricted: bool, ttl_s: int) -> tuple[str, str]:  # noqa: FBT001 DZ2 taban (ADR-094)
        r = await self._request("POST", "/key/generate", json={
            "team_id": team_id, "duration": f"{ttl_s}s",
            "key_alias": f"{slug}/gomme-{assistant_slug}-{secrets.token_hex(4)}",
            "metadata": {"tenant_id": str(tenant_id), "purpose": EMBED_PURPOSE, "user_groups": list(groups),
                         "embed": {"assistant": assistant_slug, "restricted": restricted}},
        })
        await self._ok(r)
        body = r.json()
        return body.get("token") or body.get("token_id") or "", body["key"]

    async def delete_key(self, key_id: str) -> None:
        await self._ok(await self._request("POST", "/key/delete", json={"keys": [key_id]}))

    @staticmethod
    async def _ok(r: httpx.Response) -> None:
        if r.status_code != 200:  # noqa: PLR2004 DZ2 taban (ADR-094)
            raise AppError.shared(Shared.GATEWAY_UNAVAILABLE)
