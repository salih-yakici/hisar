import hashlib
import json
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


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


def request_fingerprint(body: dict) -> str:
    """Idempotency için istek özeti: aynı anahtar + farklı gövde ayırt edilsin."""
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
