from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from datetime import datetime
from typing import Any

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from hisar_core.ratelimit import PER_DAY, RateBucket
from modules.platform.contract import INTERNAL_PURPOSES, current_tenant
from modules.platform.domain.api_key import ApiKey, request_fingerprint
from modules.platform.domain.billing import Billing
from modules.platform.ports import ApiKeyGateway, PlatformScope, RateLimiter
from modules.platform.services.users import actor_user_id

IDEMPOTENCY_SCOPE = "api_keys.create"
KEY_CREATE_BUCKET = RateBucket("key-create", PER_DAY, "key_create_per_day")


@dataclass(frozen=True)
class CreatedKey:
    key: ApiKey
    secret: str | None      # yalnızca ilk yanıtta; tekrar (replay) None
    replayed: bool


class ApiKeysService:
    """Kiracının LiteLLM anahtarları (docs/03). Tek doğruluk kaynağı LiteLLM; portal anahtar tablosu tutmaz."""

    def __init__(self, scope: PlatformScope, gateway: ApiKeyGateway, limiter: RateLimiter) -> None:
        self._scope, self._gateway, self._limiter = scope, gateway, limiter

    async def list(self, actor: Principal) -> list[ApiKey]:
        """Harcama ve bütçe kurum fiyatıyla (LiteLLM liste biriminde tutar; ADR-030)."""
        team = await self._team(actor)
        billing = await self._billing(actor)
        return [_priced(k, billing) for k in _customer_keys(await self._gateway.list_keys(team))]

    async def create(self, actor: Principal, name: str, max_budget: float | None, rpm_limit: int | None,
                     idempotency_key: str | None) -> CreatedKey:
        actor.require(Perm.API_KEYS_MANAGE)
        fingerprint = request_fingerprint({"name": name, "max_budget": max_budget, "rpm_limit": rpm_limit})
        async with self._scope(actor.tenant_id) as uow:
            tenant, team = await current_tenant(uow.tenants), await uow.tenants.litellm_team()
            billing = await uow.billing.get()
            limits = await uow.effective_limits()
            per_day, max_keys = limits[Limit.KEY_CREATE_PER_DAY], limits[Limit.KEYS_PER_TENANT]
            if idempotency_key:
                stored = await uow.idempotency.reserve(IDEMPOTENCY_SCOPE, idempotency_key, fingerprint)
                if stored is not None:
                    return CreatedKey(_from_dict(stored), None, replayed=True)
        if team is None:
            await self._release(actor, idempotency_key)
            raise AppError("tenant_not_active", 403, "Kurum hesabı henüz hazır değil")

        try:
            if len(_customer_keys(await self._gateway.list_keys(team))) >= max_keys:
                raise AppError("key_limit_reached", 409, f"Anahtar sınırı ({max_keys}) dolu; kullanılmayanı sil")
            # Yalnızca OLUŞTURULAN anahtar sayılır: sınıra takılan ya da geçitte başarısız olan deneme sayacı
            # artırmaz (önce sayaç artıyordu; sınır dolunca her deneme bekleme süresini fiilen uzatıyordu)
            if await self._limiter.used(KEY_CREATE_BUCKET.key(actor.tenant_id)) >= per_day:
                raise AppError("key_create_limit", 429, f"Günlük anahtar oluşturma sınırı ({per_day}) aşıldı",
                               [{"field": "limit", "issue": str(per_day)}])
            # Bütçe kurumun para biriminde girilir; LiteLLM liste biriminde keser (bütçe / çarpan)
            key, secret = await self._gateway.create_key(team, actor.tenant_id, tenant.slug, name,
                                                         billing.to_list(max_budget), rpm_limit)
            key = _priced(key, billing)
            await self._limiter.hit(KEY_CREATE_BUCKET.key(actor.tenant_id), per_day, KEY_CREATE_BUCKET.window_s)
        except Exception:
            await self._release(actor, idempotency_key)
            raise

        async with self._scope(actor.tenant_id) as uow:
            if idempotency_key:
                await uow.idempotency.complete(IDEMPOTENCY_SCOPE, idempotency_key, asdict(key))  # sırsız
            await uow.audit.append("api_key.created", resource=key.id, actor_type="user",
                                   user_id=await actor_user_id(uow, actor), detail={"by": actor.subject, "name": name})
        return CreatedKey(key, secret, replayed=False)

    async def delete(self, actor: Principal, key_id: str) -> None:
        actor.require(Perm.API_KEYS_MANAGE)
        team = await self._team(actor)
        key = await self._gateway.get_key(key_id)
        if key is None or key.team_id != team:      # başka kiracının anahtarı: 404 (varlık sızmaz)
            raise AppError("not_found", 404, "Anahtar bulunamadı")
        await self._gateway.delete_key(key_id)
        async with self._scope(actor.tenant_id) as uow:
            await uow.audit.append("api_key.deleted", resource=key_id, actor_type="user",
                                   user_id=await actor_user_id(uow, actor),
                                   detail={"by": actor.subject, "name": key.name})

    async def _billing(self, actor: Principal) -> Billing:
        async with self._scope(actor.tenant_id) as uow:
            return await uow.billing.get()

    async def _team(self, actor: Principal) -> str:
        async with self._scope(actor.tenant_id) as uow:
            team = await uow.tenants.litellm_team()
        if team is None:
            raise AppError("tenant_not_active", 403, "Kurum hesabı henüz hazır değil")
        return team

    async def _release(self, actor: Principal, idempotency_key: str | None) -> None:
        if idempotency_key:
            async with self._scope(actor.tenant_id) as uow:
                await uow.idempotency.release(IDEMPOTENCY_SCOPE, idempotency_key)


def _customer_keys(keys: list[ApiKey]) -> list[ApiKey]:
    """Portalın kısa ömürlü sohbet anahtarları müşterinin listesinde görünmez, sınıra sayılmaz.
    Askıya almada ise hepsi engellenir (gateway düzeyinde filtre yok)."""
    return [k for k in keys if k.purpose not in INTERNAL_PURPOSES]


def _from_dict(d: dict[str, Any]) -> ApiKey:     # anahtar geçidinin `asdict` biçimi (idempotency yanıtı)
    created = d.get("created_at")
    fields: dict[str, Any] = {**d, "created_at": datetime.fromisoformat(created) if isinstance(created, str)
                              else created}
    return ApiKey(**fields)


def _priced(key: ApiKey, billing: Billing) -> ApiKey:
    if billing.price_factor == 1:
        return key
    return replace(key, spend=round(billing.to_customer(key.spend), 6),
                   max_budget=None if key.max_budget is None else round(billing.to_customer(key.max_budget), 2))
