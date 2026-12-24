"""Metin denetimi (KS): portal Dene'si (kaydedilmemiş profil taslağı da) ve dış koruma API'si aynı motoru kullanır.
İki taşıma (B3): süreç içi servis (guard-service) ve HTTP istemcisi (portal-api → guard-service iç ucu). Çağıranın
yetkisi taşıma katmanında denetlenir; kurum kimliği kanıttan gelir."""
from __future__ import annotations

from typing import Protocol
from uuid import UUID

from modules.guard.contract.types import CheckResult, JudgeScope, Policy, ProfileRef, Side, Source


class GuardServiceUnavailableError(Exception):
    """Koruma Servisi'ne ulaşılamadı ya da yanıtı kullanılamadı (HTTP taşıması). Bileşim kendi hata koduna çevirir
    (portal Dene: `guard_service_unavailable`, adım 11); agent-service K3 kuralıyla sürer."""


class GuardChecks(Protocol):
    async def check(self, tenant_id: UUID, target: ProfileRef | Policy, side: Side, text: str,
                    source: Source, judge_scope: JudgeScope = JudgeScope.EXCERPT) -> CheckResult:
        """`target`: kayıtlı profil (kimlik / ad / kurum varsayılanı) ya da kaydedilmemiş taslak. Metin saklanmaz,
        loglanmaz; `Source.TRY` Etkinlik'e sayılmaz. Bilinmeyen ya da başka kurumun profili 404
        (`guard_profile_not_found`); metin sınırı 422 (`guard_text_too_long`); HTTP taşımasında servise
        ulaşılamazsa `GuardServiceUnavailableError`. `judge_scope = FULL`: yargıç metnin tamamına bakar; bir parça
        bile denetlenemezse sonuç `unchecked` (HTTP taşımasında yalnızca `Source.GATEWAY` ile, yoksa 422)."""
        ...
