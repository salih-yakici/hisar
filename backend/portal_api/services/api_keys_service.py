from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime

from hisar_core.errors import AppError
from hisar_core.identity import Principal, Role
from hisar_core.limits import Limit
from portal_api.domain.api_key import INTERNAL_PURPOSES, ApiKey, request_fingerprint
from portal_api.ports import ApiKeyGateway, RateLimiter, TenantScope

IDEMPOTENCY_SCOPE = "api_keys.create"


@dataclass(frozen=True)
class CreatedKey:
    key: ApiKey
    secret: str | None      # yalnızca ilk yanıtta; tekrar (replay) None
    replayed: bool


class ApiKeysService:
    """Kiracının LiteLLM anahtarları (docs/03). Tek doğruluk kaynağı LiteLLM; portal anahtar tablosu tutmaz."""

    def __init__(self, scope: TenantScope, gateway: ApiKeyGateway, limiter: RateLimiter) -> None:
        self._scope, self._gateway, self._limiter = scope, gateway, limiter

    async def list(self, actor: Principal) -> list[ApiKey]:
        return _customer_keys(await self._gateway.list_keys(await self._team(actor)))

    async def create(self, actor: Principal, name: str, max_budget: float | None, rpm_limit: int | None,
                     idempotency_key: str | None) -> CreatedKey:
        actor.require_role(Role.OWNER, Role.ADMIN)
        fingerprint = request_fingerprint({"name": name, "max_budget": max_budget, "rpm_limit": rpm_limit})
        async with self._scope(actor.tenant_id) as uow:
            tenant, team = await uow.tenants.get(), await uow.tenants.litellm_team()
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
            if not await self._limiter.hit(f"keycreate:{actor.tenant_id}", per_day, 86400):
                raise AppError("rate_limited", 429, "Günlük anahtar oluşturma sınırı doldu")
            key, secret = await self._gateway.create_key(team, actor.tenant_id, tenant.slug, name,
                                                         max_budget, rpm_limit)
        except Exception:
            await self._release(actor, idempotency_key)
            raise

        async with self._scope(actor.tenant_id) as uow:
            if idempotency_key:
                await uow.idempotency.complete(IDEMPOTENCY_SCOPE, idempotency_key, asdict(key))  # sırsız
            await uow.audit.append("api_key.created", resource=key.id, actor_type="user",
                                   detail={"by": actor.subject, "name": name})
        return CreatedKey(key, secret, replayed=False)

    async def delete(self, actor: Principal, key_id: str) -> None:
        actor.require_role(Role.OWNER, Role.ADMIN)
        team = await self._team(actor)
        key = await self._gateway.get_key(key_id)
        if key is None or key.team_id != team:      # başka kiracının anahtarı: 404 (varlık sızmaz)
            raise AppError("not_found", 404, "Anahtar bulunamadı")
        await self._gateway.delete_key(key_id)
        async with self._scope(actor.tenant_id) as uow:
            await uow.audit.append("api_key.deleted", resource=key_id, actor_type="user",
                                   detail={"by": actor.subject, "name": key.name})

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


def _from_dict(d: dict) -> ApiKey:
    created = d.get("created_at")
    return ApiKey(**{**d, "created_at": datetime.fromisoformat(created) if isinstance(created, str) else created})
