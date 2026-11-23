from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from hisar_core.digest import canonical_digest


class KeyStatus(StrEnum):
    ACTIVE = "active"
    BLOCKED = "blocked"


@dataclass(frozen=True)
class ApiKey:
    """LiteLLM sanal anahtarının portalda görünen hali. Ham anahtar burada YOK."""

    id: str                 # LiteLLM anahtar özeti (token hash)
    team_id: str | None
    name: str
    masked: str
    max_budget: float | None
    rpm_limit: int | None
    spend: float
    blocked: bool
    created_at: datetime | None
    # metadata.purpose: "portal-chat" = portalın kısa ömürlü sohbet anahtarı (docs/03); listede görünmez
    purpose: str | None = None

    @property
    def status(self) -> KeyStatus:
        return KeyStatus.BLOCKED if self.blocked else KeyStatus.ACTIVE


@dataclass(frozen=True)
class VerifiedKey:
    """Müşteri arka ucunun gönderdiği ham anahtarın LiteLLM'deki kaydı (gömme oturumu açarken)."""

    tenant_id: str | None       # metadata.tenant_id (iddia; takım eşleşmesiyle doğrulanır, Z9)
    team_id: str | None
    blocked: bool
    purpose: str | None


def request_fingerprint(body: Mapping[str, object]) -> str:
    """Idempotency için istek özeti: aynı anahtar + farklı gövde ayırt edilsin."""
    return canonical_digest(body)
