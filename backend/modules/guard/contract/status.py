"""Koruma Servisi durumu (KS K3): servis erişilebilir mi, seçili yargıç modeli ve sağlığı. guard-service iç ucu
`GET /internal/status` (portal-api, ops-api; B3 HTTP) bu biçimi taşır; portal Koruma sayfası ve ops koruma modeli kartı
sağlıksızsa uyarı gösterir. Metin yok, yalnızca model adı, zaman ve neden."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

JUDGE_ERROR_WINDOW_S = 600          # son yargıç hatası bu kadar yeniyse yargıç sağlıksız (GuardJudgeUnavailable: 10 dk)


@dataclass(frozen=True)
class JudgeError:
    at: datetime
    reason: str                     # unavailable | timeout


@dataclass(frozen=True)
class ServiceStatus:
    """`reachable` False: servise ulaşılamadı (istekler denetimsiz geçiyor). `judge_model` None: koruma modeli kapalı
    (anlam katmanı denetlenmiyor, uyarı değil). `judge_healthy`: model seçili ve son `JUDGE_ERROR_WINDOW_S` içinde
    alarm nedenli hata yok."""
    reachable: bool
    judge_model: str | None = None
    judge_healthy: bool = False
    judge_error: JudgeError | None = None


UNREACHABLE = ServiceStatus(reachable=False)


class GuardStatus(Protocol):
    async def status(self) -> ServiceStatus:
        """Servise ulaşılamazsa ya da yanıt okunamazsa `UNREACHABLE` (hata yükseltmez)."""
        ...
