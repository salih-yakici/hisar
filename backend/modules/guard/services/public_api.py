"""Dış koruma API'si (KS adım 9; `/v1/guard/check`, `/v1/moderations`): müşterinin API anahtarıyla aynı motor
(`ChecksService`), kaynak `api` (Etkinlik'e sayılır). Kurum anahtarın kanıtından (çağıran gövdede kurum veremez).
Bütün metinlerin uzunluğu önce denetlenir (ya hep ya hiç); kurumun dakikalık sınırı (`guard_checks_per_minute`) her
denetlenen metin için bir sayılır (istek başına tek artırım), dolunca 429 `rate_limited`.
Metin saklanmaz, loglanmaz."""
from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from hisar_core.ratelimit import PER_MINUTE, RateBucket
from modules.guard.contract import ProfileRef, Side, Source
from modules.guard.domain.report import CheckReport
from modules.guard.ports import GuardCheckScope, RateLimiter
from modules.guard.services.checks import ChecksService

CHECK_BUCKET = RateBucket("guard-check", PER_MINUTE, "guard_checks_per_minute")


class GuardApi:
    def __init__(self, scope: GuardCheckScope, checks: ChecksService, limiter: RateLimiter) -> None:
        self._scope, self._checks, self._limiter = scope, checks, limiter

    async def _admit(self, tenant_id: UUID, texts: Sequence[str]) -> None:
        """Ya hep ya hiç: bütün metinlerin uzunluğu hız sınırından ve denetimden önce (422); sonra metinler tek
        artırımla sayılır (429; sınırı aşan istek hiçbir metni denetlemez)."""
        async with self._scope(tenant_id) as uow:
            limits = await uow.effective_limits()
        max_chars, per_minute = limits[Limit.GUARD_CHECK_MAX_CHARS], limits[Limit.GUARD_CHECKS_PER_MINUTE]
        if any(len(t) > max_chars for t in texts):
            raise AppError("guard_text_too_long", 422, f"Metin en çok {max_chars} karakter olmalı")
        if not await self._limiter.hit(CHECK_BUCKET.key(tenant_id), per_minute, CHECK_BUCKET.window_s, len(texts)):
            raise AppError("rate_limited", 429, "Dakikalık koruma denetimi sınırı doldu")

    async def check(self, tenant_id: UUID, text: str, side: Side, profile: str | None) -> CheckReport:
        """`profile`: kimlik ya da ad; yoksa kurum varsayılanı. Başka kurumun profili 404."""
        await self._admit(tenant_id, (text,))
        return await self._checks.report(tenant_id, ProfileRef(profile), side, text, Source.API)

    async def moderate(self, tenant_id: UUID, texts: Sequence[str]) -> list[CheckReport]:
        """OpenAI uyumlu: kurum varsayılan profili, girdi tarafı; her metin ayrı denetim."""
        await self._admit(tenant_id, texts)
        return [await self._checks.report(tenant_id, ProfileRef(None), Side.INPUT, t, Source.API) for t in texts]
