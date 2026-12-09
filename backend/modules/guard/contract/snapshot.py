"""Etkin kural kümesi (KS, TL kararı madde 14): agent-service araç argümanını süreç içinde guard'ın kural motoruyla
(`evaluate_rules`) maskeler; kurallar guard-service iç ucundan (`GET /internal/rules`, B3 HTTP) gelir — agent-service'e
guard tablosu yetkisi verilmez. Kural değerleri (özel kelime / kalıp, konu metni) gizli olabilir: yanıt ve önbellek log,
metrik ve DBOS'a girmez (ADR-019 madde 5)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from modules.guard.contract.rules import Pack
from modules.guard.contract.types import Mode, Rules

# İmzalı koruma belirteci (`hisar_core.job_token`, KS): hedef guard-service; çağıran süreç → imzalayan kasa anahtarı.
# Bir sürecin servis belirteci başka sürecin imzasıyla geçmez (sandbox `SIGNER_OF` emsali).
GUARD_TOKEN_AUDIENCE = "guard-service"
GUARD_TOKEN_SIGNERS = {"agent-service": "guard-agent", "runs-worker": "guard-runs"}


@dataclass(frozen=True)
class RuleSnapshot:
    """Profil + taban birleşimi: `applied` uygulanan (izle kipinde yalnızca taban), `observed` gözlenen
    ("uygulansaydı").
    `pack`: kuralların başvurduğu KVKK paketi (`evaluate_rules` ister)."""
    mode: Mode
    applied: Rules
    observed: Rules
    pack: Pack
    profile_id: UUID


class GuardRules(Protocol):
    async def rules(self, tenant_id: UUID, profile_id: UUID | None, *, semantic: bool) -> RuleSnapshot:
        """`profile_id` None, silinmiş ya da kurumda görünmeyen profil: kurum varsayılanı. Servise ulaşılamazsa
        `GuardServiceUnavailableError` — çağıran K3 kuralıyla maskesiz sürer ve uyarır."""
        ...
