"""`GuardChecks`'in HTTP uygulaması (B3): portal-api Dene'si (`try`) ve proje talimatı kaydı (`gateway`, KPT) →
guard-service `POST /internal/check`. Yargıç anahtarını yalnızca guard-service üretebildiği için portalın denetimi
süreç içinde koşmaz (yönetim geçidi kuralı, adım 9a)."""
from __future__ import annotations

from uuid import UUID

from modules.guard.adapters.http_transport import HttpGuardTransport
from modules.guard.contract import (
    CheckResult,
    GuardServiceUnavailableError,
    JudgeScope,
    Policy,
    ProfileRef,
    Side,
    Source,
)
from modules.guard.domain.policy import policy_to_json
from modules.guard.domain.wire import result_from_json


class HttpGuardChecks:
    def __init__(self, transport: HttpGuardTransport) -> None:
        self._t = transport

    async def check(self, tenant_id: UUID, target: ProfileRef | Policy, side: Side, text: str,
                    source: Source, judge_scope: JudgeScope = JudgeScope.EXCERPT) -> CheckResult:
        """`judge_scope` yalnızca varsayılandan farklıysa gönderilir: alanı tanımayan eski guard-service Dene'yi
        sürdürür, kapsam isteyen kaydı 422 ile reddeder (dağıtım arası denetimsiz kayıt olmaz)."""
        body = {"tenant_id": str(tenant_id), "side": side.value, "text": text, "source": source.value,
                "profile": target.value if isinstance(target, ProfileRef) else None,
                "policy": policy_to_json(target) if isinstance(target, Policy) else None}
        if judge_scope != JudgeScope.EXCERPT:
            body["judge_scope"] = judge_scope.value
        data = await self._t.request("POST", "/internal/check", body=body)
        try:
            return result_from_json(data)
        except ValueError:
            raise GuardServiceUnavailableError("guard-service yanıtı okunamadı") from None
