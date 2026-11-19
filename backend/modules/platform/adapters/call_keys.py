"""`CallKeys` uygulaması (H20 adım 9): LiteLLM'de kurum takımına kısa ömürlü anahtar, Redis'te önbellek, dakikalık
sınır. Önce portal-api `ChatService`'teydi; değerlendirme de aynı yoldan çağırsın diye platformun sözleşmesi oldu."""
from __future__ import annotations

import logging
from typing import Protocol
from uuid import UUID

from hisar_core.errors import AppError
from modules.platform.contract import BATCH_KEY_TTL_S, CALL_KEY_CACHE_S, CALL_KEY_TTL_S

log = logging.getLogger("hisar.platform")


class KeyIssuer(Protocol):
    """LiteLLM yönetimi (master key; portal-api'nin adaptörü)."""

    async def create_chat_key(self, team_id: str, tenant_id: UUID, slug: str, groups: tuple[str, ...],
                              ttl_s: int, user: str | None = None, manager: bool = False,
                              task_id: UUID | None = None, task_level: int = 0, tpm_limit: int = 0,
                              max_budget: float | None = None) -> tuple[str, str]: ...

    async def delete_key(self, key_id: str) -> None: ...


class KeyCache(Protocol):
    async def get(self, tenant_id: UUID, subject: str, groups: tuple[str, ...]) -> str | None: ...

    async def put(self, tenant_id: UUID, subject: str, groups: tuple[str, ...], key_id: str, secret: str,
                  ttl_s: int) -> str | None: ...

    async def drop(self, tenant_id: UUID, subject: str, groups: tuple[str, ...]) -> None: ...


class Limiter(Protocol):
    async def hit(self, bucket: str, limit: int, window_s: int) -> bool: ...


class PlatformCallKeys:
    def __init__(self, issuer: KeyIssuer, cache: KeyCache, limiter: Limiter) -> None:
        self._issuer, self._cache, self._limiter = issuer, cache, limiter

    async def admit(self, tenant_id: UUID, per_minute: int) -> None:
        if not await self._limiter.hit(f"agent:{tenant_id}", per_minute, 60):
            raise AppError("rate_limited", 429, "Dakikalık asistan sınırı doldu")

    async def key(self, tenant_id: UUID, team: str, slug: str, subject: str, groups: tuple[str, ...],
                  manager: bool = False, background: bool = False) -> str:
        """`background`: kullanıcısız portal işi (değerlendirme koşusu; SG F2 K3) — ayrı amaç, ayrı önbellek."""
        variant = _variant(groups, manager, background)   # rol değişince önbellekteki eski anahtar kullanılmaz
        cached = await self._cache.get(tenant_id, subject, variant)
        if cached:
            return cached
        key_id, secret = await self._issuer.create_chat_key(team, tenant_id, slug, groups, CALL_KEY_TTL_S,
                                                            user=subject, manager=manager, background=background)
        previous = await self._cache.put(tenant_id, subject, variant, key_id, secret, CALL_KEY_CACHE_S)
        if previous and previous != key_id:
            try:
                await self._issuer.delete_key(previous)      # süresi dolmuş anahtarlar LiteLLM'de birikmesin
            except AppError:
                log.warning("chat_key.cleanup_deferred")
        return secret

    async def task_key(self, tenant_id: UUID, team: str, slug: str, subject: str, groups: tuple[str, ...],
                       manager: bool, task_id: UUID, level: int = 0, tpm: int = 0, max_spend_cents: int = 0) -> str:
        """Otonom görev koşusu (OT O1): sahibinin kimliği ve gruplarıyla, görev kimlikli, önbelleğe girmeyen yeni
        anahtar (koşu kuyrukta beklerken geçerli kalsın diye çağrı anahtarı ömrü). Kaydı süresi dolunca LiteLLM'de
        geçersizleşir."""
        _, secret = await self._issuer.create_chat_key(team, tenant_id, slug, groups, CALL_KEY_TTL_S, user=subject,
                                                       manager=manager, task_id=task_id, task_level=level,
                                                       tpm_limit=tpm,
                                                       max_budget=max_spend_cents / 100 if max_spend_cents else None)
        return secret

    async def fresh_key(self, tenant_id: UUID, team: str, slug: str, subject: str, groups: tuple[str, ...],
                        manager: bool = False) -> str:
        _, secret = await self._issuer.create_chat_key(team, tenant_id, slug, groups, CALL_KEY_TTL_S, user=subject,
                                                       manager=manager)
        return secret

    async def batch_key(self, tenant_id: UUID, team: str, slug: str, subject: str) -> str:
        # Kullanıcısız iş (toplu ses, SG F2 K3): oturum yokken de geçerli, kurum belirteci istenmez
        _, secret = await self._issuer.create_chat_key(team, tenant_id, slug, (), BATCH_KEY_TTL_S, user=subject,
                                                       background=True)
        return secret

    async def renew(self, tenant_id: UUID, subject: str, groups: tuple[str, ...], manager: bool = False,
                    background: bool = False) -> None:
        await self._cache.drop(tenant_id, subject, _variant(groups, manager, background))


def _variant(groups: tuple[str, ...], manager: bool, background: bool = False) -> tuple[str, ...]:
    """Önbellek anahtarı: gruplar + rol ve iş işareti (grup biçimine uymayan, çakışmaz)."""
    return (*groups, *(("@yonetici",) if manager else ()), *(("@is",) if background else ()))
